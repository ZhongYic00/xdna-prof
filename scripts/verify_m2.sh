#!/usr/bin/env bash
# M2 gate: host-side trace parsing/clock/Perfetto; hardware leg is opt-in.
set -euo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
BIN="$ROOT/bin/xdna-prof"
PY=${XDNA_PYTHON:-${ARTLITE_PYTHON:-$HOME/Github/artlite/.venv/bin/python}}
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

echo "[1/4] trace parser + anchor + Perfetto tests"
"$PY" -m pytest "$ROOT/tests/test_trace.py" -q

echo "[2/4] host-only report from a synthetic trace"
"$PY" - "$ROOT" "$tmp" <<'EOF'
import json, sys
sys.path.insert(0, f"{sys.argv[1]}/src")
from xdna_prof import schema
from xdna_pti import trace

def events(n):
    ev = [{"name": "process_name", "ph": "M", "pid": 1, "args": {"name": "core_trace for tile2,0"}}]
    for i in range(n):
        ev.append({"name": "INSTR_EVENT_0", "ph": "B", "pid": 1, "tid": 0, "ts": 10 + i * 400, "args": {}})
        ev.append({"name": "INSTR_EVENT_1", "ph": "B", "pid": 1, "tid": 1, "ts": 343 + i * 400, "args": {}})
    return ev

rep = trace.report([trace.parse_events(events(2))], command=["x"], returncode=0,
                   out_dir=sys.argv[2], config={})
with open(f"{sys.argv[1]}/src/xdna_prof/schemas/xdna.trace.v1.json") as f:
    errs = schema.validate(rep, json.load(f))
assert not errs, errs
pf = trace.to_perfetto(rep)
assert len([e for e in pf if e["ph"] == "X"]) == 2
print("  ok: report valid, 2 X events")
EOF

echo "[3/4] hardware leg"
if [ "${XDNA_HW:-0}" != "1" ]; then
  echo "  skipped (set XDNA_HW=1 to trace one GELU dispatch)"
else
  LOCK="$HOME/Packages/NPU/tools/npu_lock.sh"
  [ -x "$LOCK" ] && "$LOCK" acquire "xdna-prof-verify-m2" >/dev/null
  trap '[ -x "$LOCK" ] && "$LOCK" release >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT
  cd "$HOME/Github/artlite"
  "$BIN" trace --size 262144 --profile-dir "$tmp/pdir" --out "$tmp/t.json" --perfetto "$tmp/p.json" --no-print -- \
    "$PY" -c "import numpy as np; from ml_dtypes import bfloat16; from tests.operators.elementwise import GeluOperator; \
op=GeluOperator(size=64*512, num_columns=1, tile_size=512).compile(); op.run(np.zeros(64*512, dtype=bfloat16))"
  "$PY" - "$ROOT" "$tmp" <<'EOF'
import glob, json, struct, sys
import numpy as np
root, tmp = sys.argv[1], sys.argv[2]
sys.path.insert(0, f"{root}/src")
from xdna_prof import schema
with open(f"{root}/src/xdna_prof/schemas/xdna.trace.v1.json") as f:
    sch = json.load(f)
rep = json.load(open(f"{tmp}/t.json"))
assert not schema.validate(rep, sch)
assert rep["summary"]["count"] >= 64, rep["summary"]
assert rep["clock"]["confidence"] == "high", rep["clock"]
pf = json.load(open(f"{tmp}/p.json"))
assert len([e for e in pf if e["ph"] == "X"]) >= 64
# 64-byte in-BO header survives the dump and is exposed by the converter
tt = sorted(glob.glob(f"{tmp}/pdir/*.ttbin"))[0]
raw = np.fromfile(tt, dtype=np.uint32)
assert int(raw[-16]) == 0x48444E58, "in-BO header magic missing"
conv = sorted(glob.glob(f"{tmp}/pdir/*.json"))[0]
ev = json.load(open(conv))
assert any(e.get("name") == "xdna_run_header" for e in ev)
print(f"  ok: {rep['summary']['count']} windows, anchor={rep['clock']['source']}, "
      f"median={rep['summary']['median']} cycles, in-BO header present")
EOF
  [ -x "$LOCK" ] && "$LOCK" release >/dev/null || true
fi

echo "[4/4] two-worker trace requires --lateral (optional, XDNA_HW2=1)"
if [ "${XDNA_HW2:-0}" != "1" ]; then
  echo "  skipped"
else
  LOCK="$HOME/Packages/NPU/tools/npu_lock.sh"
  [ -x "$LOCK" ] && "$LOCK" acquire "xdna-prof-verify-m2b" >/dev/null
  trap '[ -x "$LOCK" ] && "$LOCK" release >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT
  cd "$HOME/Github/artlite"
  "$BIN" trace --size 1048576 --tiles first:2 --lateral --out "$tmp/t2.json" --no-print -- \
    "$PY" -c "import numpy as np; from ml_dtypes import bfloat16; from tests.operators.elementwise import GeluOperator; \
op=GeluOperator(size=2*64*512, num_columns=2, tile_size=512).compile(); op.run(np.zeros(2*64*512, dtype=bfloat16))"
  "$PY" - "$tmp/t2.json" <<'EOF'
import json, sys
rep = json.load(open(sys.argv[1]))
assert len(rep["tiles"]) == 2 and rep["summary"]["count"] >= 128, (rep["tiles"], rep["summary"])
print(f"  ok: 2 tiles, {rep['summary']['count']} windows")
EOF
  [ -x "$LOCK" ] && "$LOCK" release >/dev/null || true
fi

echo "[5/5] 8-worker rotate (optional, XDNA_HW_ROTATE=1)"
if [ "${XDNA_HW_ROTATE:-0}" != "1" ]; then
  echo "  skipped"
else
  LOCK="$HOME/Packages/NPU/tools/npu_lock.sh"
  [ -x "$LOCK" ] && "$LOCK" acquire "xdna-prof-verify-m2rot" >/dev/null
  trap '[ -x "$LOCK" ] && "$LOCK" release >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT
  cd "$HOME/Github/artlite"
  "$BIN" trace --size 4194304 --lateral --rotate 2 --worker-count 8 \
    --out "$tmp/rot.json" --no-print -- \
    "$PY" -c "import numpy as np; from ml_dtypes import bfloat16; from tests.operators.elementwise import GeluOperator; \
op=GeluOperator(size=8*64*512, num_columns=8, tile_size=512).compile(); op.run(np.zeros(8*64*512, dtype=bfloat16))"
  "$PY" - "$tmp/rot.json" <<'EOF'
import json, sys
rep = json.load(open(sys.argv[1]))
assert len(rep["tiles"]) == 8, rep["tiles"]
assert rep["summary"]["count"] >= 480, rep["summary"]
assert rep["summary"]["median_clean"] is not None
print(f"  ok: {rep['summary']['count']}/512 windows, {len(rep['tiles'])} tiles, "
      f"clean median {rep['summary']['median_clean']}")
EOF
  [ -x "$LOCK" ] && "$LOCK" release >/dev/null || true
fi

echo "M2 PASS"
