#!/usr/bin/env bash
# M0 gate: static tools must work with no device and reproduce their own output.
set -euo pipefail

ROOT=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
BIN="$ROOT/bin/xdna-sched"
PY=${XDNA_PYTHON:-${ARTLITE_PYTHON:-$HOME/Github/artlite/.venv/bin/python}}
export PYTHONPATH="$ROOT/src${PYTHONPATH:+:$PYTHONPATH}"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

mapfile -t K < <(find "$HOME/.cache/artlite" -name kernel.cc 2>/dev/null | head -3)
if [ "${#K[@]}" -lt 3 ]; then
  echo "M0: need at least 3 cached artlite RTC kernels; run a few artlite tests first" >&2
  exit 1
fi

echo "[1/6] machine"
"$PY" -m xdna_prof.cli machine --json > "$tmp/machine.json"
"$PY" - "$tmp/machine.json" <<'EOF'
import json, sys
d = json.load(open(sys.argv[1]))
assert d["schema"] == "xdna.machine/v1" and d["clock_hz"] == 1_810_000_000
print("  ok: machine schema + clock")
EOF

echo "[2/6] schedule 3 kernels + schema validation"
for i in 0 1 2; do
  "$BIN" schedule "${K[$i]}" --json "$tmp/k$i.json" --no-print
done
"$PY" - "$ROOT" "$tmp" <<'EOF'
import json, sys
root, tmp = sys.argv[1], sys.argv[2]
sys.path.insert(0, f"{root}/src")
from xdna_prof import schema
sch = json.load(open(f"{root}/src/xdna_prof/schemas/xdna.sched.v1.json"))
for i in range(3):
    rep = json.load(open(f"{tmp}/k{i}.json"))
    errs = schema.validate(rep, sch)
    assert not errs, errs
    assert rep["loops"], "no loops"
print("  ok: 3 reports valid")
EOF

echo "[3/6] determinism (same input -> same bytes)"
"$BIN" schedule "${K[0]}" --json "$tmp/k0b.json" --no-print
cmp "$tmp/k0.json" "$tmp/k0b.json"
echo "  ok: byte-identical"

echo "[4/6] analyze + schema validation"
"$BIN" analyze "$tmp/k0.json" --macs 1000000 --bytes 500000 --json "$tmp/a.json" --no-print
"$PY" - "$ROOT" "$tmp/a.json" <<'EOF'
import json, sys
root, path = sys.argv[1], sys.argv[2]
sys.path.insert(0, f"{root}/src")
from xdna_prof import schema
an = json.load(open(f"{root}/src/xdna_prof/schemas/xdna.analysis.v1.json"))
rep = json.load(open(path))
errs = schema.validate(rep, an)
assert not errs, errs
assert rep["sol"]["bound"] in ("slot", "mac", "ddr"), rep["sol"]
print("  ok: analysis valid, bound =", rep["sol"]["bound"])
EOF

echo "[5/6] txn: self-equal, cross-build non-equal"
"$BIN" txn "$(dirname "${K[0]}")" "$(dirname "${K[0]}")" --json "$tmp/t_self.json" --no-print
"$BIN" txn "$(dirname "${K[0]}")" "$(dirname "${K[1]}")" --json "$tmp/t_cross.json" --no-print
"$PY" - "$tmp" <<'EOF'
import json, sys
tmp = sys.argv[1]
a = json.load(open(f"{tmp}/t_self.json"))
b = json.load(open(f"{tmp}/t_cross.json"))
assert a["equal"] is True and a["changed"] == []
assert b["equal"] is False and b["changed"]
print("  ok: txn self-equal, cross-build changed =", b["counts"]["changed"])
EOF

echo "[6/6] pytest"
"$PY" -m pytest "$ROOT/tests" -q

echo "M0 PASS"
