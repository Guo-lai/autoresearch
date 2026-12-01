#!/bin/bash
# M13 结构核对：下载各小型 P300 数据集前 2 名被试并输出 run/字符结构（不做分类）
set -euo pipefail
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export MNE_DATA=${DATA_DIR}/mne_data MOABB_RESULTS=/tmp/moabb_results
export MOABB_DOWNLOAD_PROVIDER=upstream
cd ${PROJECT_ROOT}/m13-p300-split
PY=${RUNNER_DIR}/venvs/moabb/bin/python
$PY -c "import mne,moabb;print('mne',mne.__version__,'moabb',moabb.__version__)"
$PY structure_check.py "${1:-BNCI2014_008,BNCI2014_009,EPFLP300,BI2013a}" "${2:-structure_out.json}"
df -h ${HOME_DIR} | tail -1
