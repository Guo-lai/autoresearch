# source me: native WSL python + runner venv packages (no Docker)
export MOABB_DOWNLOAD_PROVIDER=upstream OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=${RUNNER_DIR}/venvs/moabb/lib/python3.12/site-packages
export MNE_DATA=${DATA_DIR}/mne_data MOABB_RESULTS=/tmp/moabb_results
export MPLCONFIGDIR=/tmp/mpl-m11
PY=/usr/bin/python3
