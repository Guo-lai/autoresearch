#!/usr/bin/env bash
# DEVIATIONS 8 calibration: frozen audit.py (non-engineering, 5 seeds) on development subjects only, then compare
# with the replication smoke files. Submit ONLY after the formal run has ended and runner is otherwise idle.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
export MNE_DATA=${DATA_DIR}/mne_data
export MOABB_DOWNLOAD_PROVIDER=upstream
export PYTHONDONTWRITEBYTECODE=1
unset M13_SEEDS
set -uo pipefail
D=${PROJECT_ROOT}/m13-p300-split
PY=${RUNNER_DIR}/venvs/moabb/bin/python
OUT=$D/calibration/out
mkdir -p "$OUT"
cd "$D" || exit 2
"$PY" - <<'PY' || exit 3
import json, hashlib
f = json.load(open("FROZEN.json"))
items = f["sha256"]
bad = [p for p, h in items.items() if isinstance(h, str) and len(h) == 64 and hashlib.sha256(open(p, "rb").read()).hexdigest() != h]
print("frozen check:", "OK" if not bad else bad); raise SystemExit(1 if bad else 0)
PY
for ds in BNCI2014_008 BNCI2014_009; do
  for kind in main null; do
    f=$OUT/$ds-1-$kind.json
    [ -s "$f" ] && { echo "skip $f"; continue; }
    flag=""; [ $kind = null ] && flag=--null
    echo "run $ds 1 $kind $(date -u +%FT%TZ)"
    "$PY" audit.py $ds 1 "$f" $flag > "$OUT/$ds-1-$kind.log" 2>&1; echo "rc=$? $ds $kind $(date -u +%FT%TZ)"
  done
done
"$PY" calibration/calibrate.py "$OUT" > "$OUT/calibration.json"; echo "calibrate rc=$?"
