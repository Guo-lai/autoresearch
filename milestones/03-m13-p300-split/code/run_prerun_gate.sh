#!/usr/bin/env bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
export MNE_DATA=${DATA_DIR}/mne_data
export MOABB_DOWNLOAD_PROVIDER=upstream
set -euo pipefail
cd ${PROJECT_ROOT}/m13-p300-split  # absolute: runner executes a snapshot copy of this script
# Keep this wrapper full-only. Optional declared missing list is forwarded.
for arg in "$@"; do
    case "$arg" in --datasets*|--subjects*|--formal|--check-only) echo "full gate only" >&2; exit 2;; esac
done
exec ${RUNNER_DIR}/venvs/moabb/bin/python prerun_gate.py "$@"
