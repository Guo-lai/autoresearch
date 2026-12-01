#!/bin/bash
# M11 formal run (PREREGISTRATION.md). Native WSL python, no Docker. Only after FROZEN.json exists.
# Resumable: a subject whose results file already carries the frozen audit.py sha256 is skipped.
# Order: Lee 5-54 (confirmatory), BNCI2014_001 1-9, BNCI2014_004 1-9, then stats.py.
set -eu
D=${PROJECT_ROOT}/m11-a3-shuffle-vs-block
cd "$D"
. ./env.sh
[ -f FROZEN.json ] || { echo "FROZEN.json missing; not running"; exit 3; }
"$PY" - <<'EOF' || exit 4
import hashlib, json, sys
from pathlib import Path
d = Path.cwd(); fr = json.load(open("FROZEN.json"))["sha256"]
files = ["audit.py", "stats.py", "PREREGISTRATION.md", "tests_cv.py", "tests_stats.py", "loader_check.py", "env.sh"]
paths = {f: d / f for f in files}
paths["a3_structure_out.txt"] = d.parent / "m10-candidates" / "a3_structure_out.txt"
bad = [k for k, p in paths.items() if hashlib.sha256(p.read_bytes()).hexdigest() != fr[k]]
sys.exit(f"STOP: differs from FROZEN.json: {bad}" if bad else 0)
EOF
SHA=$(sha256sum audit.py | cut -d' ' -f1)
mkdir -p results
done_ok() { [ -f "results/$1_s$2.json" ] && grep -q "\"code_sha256\": \"$SHA\"" "results/$1_s$2.json"; }
for s in $(seq 5 54); do done_ok lee "$s" || { echo "== lee $s $(date -u +%H:%M:%S)"; "$PY" audit.py lee "$s" --workers 4; }; done
for ds in bnci1 bnci4; do
  for s in 1 2 3 4 5 6 7 8 9; do done_ok "$ds" "$s" || { echo "== $ds $s $(date -u +%H:%M:%S)"; "$PY" audit.py "$ds" "$s" --workers 4; }; done
done
echo "== stats $(date -u +%H:%M:%S)"
exec "$PY" stats.py
