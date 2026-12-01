#!/usr/bin/env bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
export MNE_DATA=${DATA_DIR}/mne_data
export MOABB_DOWNLOAD_PROVIDER=upstream
set -euo pipefail
cd ${PROJECT_ROOT}/m13-p300-split  # absolute: runner executes a snapshot copy of this script
# Read-only startup checks can use system Python in WSL (runner symlink is broken).
if [[ "${1:-}" == --check-only && $# == 1 ]]; then
    exec python3 prerun_gate.py --formal --check-only
fi
if (( $# )); then echo "usage: run_formal.sh [--check-only]" >&2; exit 2; fi
exec ${RUNNER_DIR}/venvs/moabb/bin/python prerun_gate.py --formal
