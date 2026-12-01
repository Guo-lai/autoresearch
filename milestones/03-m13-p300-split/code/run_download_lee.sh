#!/bin/bash
# M13：Lee2019_ERP 全部被试下载（约 96 GB，不做分类），每个文件下载后追加 sha256 到 lee2019_erp.sha256（数据生命周期：可按清单重下）
# 用法：run_download_lee.sh [起始被试 默认 1] [结束被试 默认 54]；已在缓存的文件 MOABB 跳过下载
set -uo pipefail
export MNE_DATA=${DATA_DIR}/mne_data MOABB_DOWNLOAD_PROVIDER=upstream HF_HUB_OFFLINE=1
cd ${PROJECT_ROOT}/m13-p300-split
PY=${RUNNER_DIR}/venvs/moabb/bin/python
for s in $(seq ${1:-1} ${2:-54}); do
  ok=0
  for try in 1 2 3; do
    if out=$($PY -c "
import moabb.datasets as D
ds = D.Lee2019_ERP()
for p in ds.data_path($s): print(p)
" 2>/tmp/lee_dl_err.$$); then ok=1; break; fi
    echo "subject $s try $try failed $(date -u +%T): $(grep -v -i warn /tmp/lee_dl_err.$$ | tail -1 | cut -c1-300)"; sleep 60
  done
  if [ $ok = 0 ]; then echo "subject $s FAILED (job error, not exclusion)"; continue; fi
  for f in $out; do
    grep -q " $f\$" lee2019_erp.sha256 2>/dev/null || sha256sum "$f" >> lee2019_erp.sha256
  done
  echo "subject $s done $(date -u +%T) $(du -sh $MNE_DATA/MNE-lee2019-erp-data | cut -f1)"
done
