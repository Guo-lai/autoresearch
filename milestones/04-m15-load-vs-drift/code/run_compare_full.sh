#!/bin/bash
# M15 第 10 节比对补全（compare_replication_full.py；runner 用，绝对路径，单线程）
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
cd ${PROJECT_ROOT}/m15-load-vs-drift || exit 9
${RUNNER_DIR}/venvs/eeg/bin/python compare_replication_full.py results_v110/replication_compare_full.json 2> results_v110/replication_compare_full.stderr
