#!/usr/bin/env bash
# M13 blind replication on confirmation subjects of the 5 small datasets (no Lee2019_ERP).
# Runs rep_audit.py unchanged (hash-checked against MANIFEST.json) on ar-runner.
# Resumable: subjects whose INDEPENDENT/<ds>/<s>.json exists with status != job_error are skipped.
# Logs are engineering-only (status/flags/time/RSS); no AUC values are printed here.
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
export MNE_DATA=${DATA_DIR}/mne_data
export MOABB_DOWNLOAD_PROVIDER=upstream
export PYTHONDONTWRITEBYTECODE=1
set -uo pipefail
REP=${PROJECT_ROOT}/replications/m13-codex
PY=${RUNNER_DIR}/venvs/moabb/bin/python
# In native WSL the venv interpreter symlink is broken: use system python3.12 + venv site-packages (README).
if ! "$PY" -c "" 2>/dev/null; then
  PY=python3.12
  export PYTHONPATH=${RUNNER_DIR}/venvs/moabb/lib/python3.12/site-packages
fi
LOG=$REP/logs-confirm/runner-small
WORK=${RUNS_DIR}/<run-id>/work
cd ${PROJECT_ROOT} || exit 2
mkdir -p "$LOG" "$REP/INDEPENDENT"

# Preflight: implementation hashes must match MANIFEST.json; hard-coded TMPDIR must be writable.
"$PY" - <<'PYEOF' || { echo "PREFLIGHT FAIL: hash mismatch"; exit 2; }
import hashlib, json, sys
rep = "${PROJECT_ROOT}/replications/m13-codex"
m = json.load(open(f"{rep}/MANIFEST.json"))
flat = json.dumps(m)
for f in ("rep_audit.py", "rep_aggregate.py"):
    h = hashlib.sha256(open(f"{rep}/{f}", "rb").read()).hexdigest()
    print(f, h, "in MANIFEST:", h in flat)
    if h not in flat:
        sys.exit(1)
PYEOF
mkdir -p "$WORK" && touch "$WORK/.w" && rm -f "$WORK/.w" || { echo "PREFLIGHT FAIL: TMPDIR $WORK not writable"; exit 3; }
echo "preflight ok $(date -u +%FT%TZ)"
[[ "${PREFLIGHT_ONLY:-0}" == 1 ]] && exit 0

declare -A SUBJ=(
  [BNCI2014_008]="2 3 4 5 6 7 8"
  [BNCI2014_009]="2 3 4 5 6 7 8 9 10"
  [BI2013a]="$(seq -s ' ' 2 24)"
  [BNCI2015_003]="2 3 4 5 6 7 8 9 10"
  [Huebner2017]="$(seq -s ' ' 2 13)"
)
for ds in BNCI2014_008 BNCI2014_009 BI2013a BNCI2015_003 Huebner2017; do
  mkdir -p "$REP/INDEPENDENT/$ds"
  for s in ${SUBJ[$ds]}; do
    out=$REP/INDEPENDENT/$ds/$s.json
    if [[ -s $out ]] && "$PY" -c "import json,sys; sys.exit(json.load(open('$out')).get('status')=='job_error')"; then
      echo "skip $ds $s (done)"; continue
    fi
    for attempt in 1 2 3; do
      t0=$(date +%s)
      "$PY" "$REP/rep_audit.py" "$ds" "$s" "$out" --null >"$LOG/$ds-$s.stdout" 2>"$LOG/$ds-$s.stderr"
      rc=$?
      echo "$ds subject=$s attempt=$attempt rc=$rc elapsed_s=$(( $(date +%s) - t0 )) UTC=$(date -u +%FT%TZ)"
      [[ $rc == 0 ]] && break
      head -1 "$LOG/$ds-$s.stderr" | sed 's/^/  stderr: /'
    done
  done
done
echo "loop finished $(date -u +%FT%TZ)"
