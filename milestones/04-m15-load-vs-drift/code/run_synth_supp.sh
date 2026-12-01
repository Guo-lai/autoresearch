#!/bin/bash
# M15 登记 v1.8 合成对照补充稳定性运行（runner 用；绝对路径，单线程 BLAS，4 进程）
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
cd ${PROJECT_ROOT}/m15-load-vs-drift || exit 9
test -f synth_results.json || { echo "missing synth_results.json"; exit 3; }
test ! -e supp_results.json || { echo "supp_results.json already exists; refusing to overwrite (single run only)"; exit 4; }
sha256sum synth.py constructions.py features.py synth_results.json
${RUNNER_DIR}/venvs/eeg/bin/python synth.py supp --workers 4
