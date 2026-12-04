#!/usr/bin/env bash
# M1 gate: planning/parsing are host-only; the hardware leg is opt-in (XDNA_HW=1)
# because it needs the NPU and the cross-session lock.
set -euo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
BIN="$ROOT/bin/xdna-prof"
PY=${XDNA_PYTHON:-${ARTLITE_PYTHON:-$HOME/Github/artlite/.venv/bin/python}}
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

echo "[1/4] sections + dry-run plan"
"$BIN" sections
"$BIN" counters --section window --tiles 8 --sample-every 10 --dry-run --out "$tmp/plan.json" --no-print
"$PY" - "$ROOT" "$tmp/plan.json" <<'EOF'
import json, sys
root, path = sys.argv[1], sys.argv[2]
sys.path.insert(0, f"{root}/src")
from xdna_prof import schema
sch = json.load(open(f"{root}/src/xdna_prof/schemas/xdna.prof.v1.json"))
rep = json.load(open(path))
errs = schema.validate(rep, sch)
assert not errs, errs
assert rep["mode"] == "plan" and rep["plan"]["reads_per_sample"] == 16
print("  ok: plan valid")
EOF

echo "[2/4] parser + report on synthetic Chromium JSON (pytest)"
"$PY" -m pytest "$ROOT/tests/test_metrics.py" "$ROOT/tests/test_cli_prof.py" -q

echo "[3/4] allowlist refuses an unknown event id"
"$PY" - "$ROOT" <<'EOF'
import sys
sys.path.insert(0, f"{sys.argv[1]}/src")
from xdna_pti import metrics
try:
    metrics.plan({"name": "bad", "pairs": ["m:999:999"]}, tiles=1, sample_every=1)
except ValueError as exc:
    assert "allowlist" in str(exc)
    print("  ok: refused before any ioctl")
else:
    raise SystemExit("allowlist did not refuse")
EOF

echo "[4/4] hardware leg"
if [ "${XDNA_HW:-0}" != "1" ]; then
  echo "  skipped (set XDNA_HW=1 to run one GELU dispatch on the NPU)"
else
  LOCK="$HOME/Packages/NPU/tools/npu_lock.sh"
  [ -x "$LOCK" ] && "$LOCK" acquire "xdna-prof-verify" >/dev/null
  trap '[ -x "$LOCK" ] && "$LOCK" release >/dev/null 2>&1 || true; rm -rf "$tmp"' EXIT
  cd "$HOME/Github/artlite"
  "$BIN" counters --section window --tiles 1 --sample-every 1 \
    --profile-dir "$tmp/pdir" --out "$tmp/hw.json" --no-print -- \
    "$PY" -c "import numpy as np; from ml_dtypes import bfloat16; from tests.operators.elementwise import GeluOperator; \
op=GeluOperator(size=64*512, num_columns=1, tile_size=512).compile(); op.run(np.zeros(64*512, dtype=bfloat16))"
  "$PY" - "$ROOT" "$tmp/hw.json" <<'EOF'
import json, sys
root, path = sys.argv[1], sys.argv[2]
sys.path.insert(0, f"{root}/src")
from xdna_prof import schema
sch = json.load(open(f"{root}/src/xdna_prof/schemas/xdna.prof.v1.json"))
rep = json.load(open(path))
errs = schema.validate(rep, sch)
assert not errs, errs
assert rep["run"]["samples"] >= 1, rep["run"]
assert rep["derived"]["window_count"] > 0
print(f"  ok: {rep['derived']['window_count']} windows, "
      f"{rep['derived']['avg_cycles_per_window']} cycles/window")
EOF
  [ -x "$LOCK" ] && "$LOCK" release >/dev/null || true
fi

echo "M1 PASS"
