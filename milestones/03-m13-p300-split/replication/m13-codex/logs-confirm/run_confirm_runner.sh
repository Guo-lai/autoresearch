#!/usr/bin/env bash
# M13 blind replication, remaining datasets, on ar-runner (11-09 Docker Claude).
# BI2013a 2..24 (all 23 earlier attempts are job_error), Huebner2017 2..13, then a pre-specified Lee2019_ERP sample
# (10 of 2..54, random.Random(20261109).sample, fixed before any formal result was read):
#   2 5 10 13 20 25 29 33 41 54
# Escalation rule fixed now: any Lee sample mismatch vs formal -> replicate all 53 Lee subjects.
# rep_audit.py runs unchanged via portable_launch.py (hash-checked; work path swapped in memory).
# MUST NOT run while the formal Lee run is active (two 5 GB-class jobs exhaust WSL's 12 GB).
# Resumable; logs are engineering-only (no AUC printed).
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
export MNE_DATA=${DATA_DIR}/mne_data
export MOABB_DOWNLOAD_PROVIDER=upstream
export PYTHONDONTWRITEBYTECODE=1
export REP_WORK=${PROJECT_ROOT}/replications/m13-codex/work-runner
set -uo pipefail
REP=${PROJECT_ROOT}/replications/m13-codex
PY=${RUNNER_DIR}/venvs/moabb/bin/python
LAUNCH=$REP/logs-confirm/portable_launch.py
LOG=$REP/logs-confirm/runner-rest
cd ${PROJECT_ROOT} || exit 2
mkdir -p "$LOG" "$REP_WORK"

# Preflight: interpreter, formal job not running, launcher selftest path.
"$PY" -c "import mne, moabb, pyriemann" || { echo "PREFLIGHT FAIL: interpreter"; exit 2; }
for j in ${RUNNER_DIR}/jobs/*m13-formal*; do
  if [[ ! -f $j/ended && ! -f $j/rc ]]; then
    echo "PREFLIGHT FAIL: formal job $j still running"; exit 4
  fi
done
REP_WORK=$REP_WORK "$PY" "$LAUNCH" "$REP/rep_audit.py" --selftest >"$LOG/selftest.out" 2>&1 || { echo "PREFLIGHT FAIL: selftest via launcher"; tail -3 "$LOG/selftest.out"; exit 3; }
echo "preflight ok $(date -u +%FT%TZ)"
[[ "${PREFLIGHT_ONLY:-0}" == 1 ]] && exit 0

declare -A SUBJ=(
  [BI2013a]="$(seq -s ' ' 2 24)"
  [Huebner2017]="$(seq -s ' ' 2 13)"
  [Lee2019_ERP]="2 5 10 13 20 25 29 33 41 54"
)
FAILED=0
for ds in BI2013a Huebner2017 Lee2019_ERP; do
  mkdir -p "$REP/INDEPENDENT/$ds"
  for s in ${SUBJ[$ds]}; do
    out=$REP/INDEPENDENT/$ds/$s.json
    if [[ -s $out ]] && "$PY" -c "import json,sys; sys.exit(json.load(open('$out')).get('status') not in ('ok','excluded'))"; then
      echo "skip $ds $s (done)"; continue
    fi
    for attempt in 1 2; do
      t0=$(date +%s)
      "$PY" "$LAUNCH" "$REP/rep_audit.py" "$ds" "$s" "$out" --null >"$LOG/$ds-$s.stdout" 2>"$LOG/$ds-$s.stderr"
      rc=$?
      echo "$ds subject=$s attempt=$attempt rc=$rc elapsed_s=$(( $(date +%s) - t0 )) UTC=$(date -u +%FT%TZ)"
      [[ $rc == 0 ]] && break
      tail -1 "$LOG/$ds-$s.stderr" | sed 's/^/  stderr: /'
    done
    [[ $rc == 0 ]] || { FAILED=$((FAILED+1)); echo "FAILED $ds $s"; }
  done
done
echo "loop finished $(date -u +%FT%TZ) failed=$FAILED"
[[ $FAILED == 0 ]] || exit 1
