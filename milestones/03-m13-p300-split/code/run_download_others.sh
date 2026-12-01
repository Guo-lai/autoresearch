#!/bin/bash
# M13：下载 Lee 以外 5 个数据集的确认集被试（11-09 01:1x UTC+8前门发现本地只有开发被试）。不做分类，只取文件、追加 sha256 到 others.sha256
# 已在缓存的文件 MOABB 跳过下载；失败被试记 FAILED（作业错误，不是排除），整份重提即可补齐
set -uo pipefail
export MNE_DATA=${DATA_DIR}/mne_data MOABB_DOWNLOAD_PROVIDER=upstream HF_HUB_OFFLINE=1
cd ${PROJECT_ROOT}/m13-p300-split
PY=${RUNNER_DIR}/venvs/moabb/bin/python
for spec in BNCI2014_008:8 BNCI2014_009:10 BI2013a:24 BNCI2015_003:10 Huebner2017:13; do
  ds=${spec%%:*}; n=${spec##*:}
  for s in $(seq 1 $n); do
    ok=0
    for try in 1 2 3; do
      if out=$($PY -c "
import moabb.datasets as D
for p in getattr(D, '$ds')().data_path($s): print(p)
" 2>/tmp/m13_dl_err.$$); then ok=1; break; fi
      echo "$ds subject $s try $try failed $(date -u +%T): $(grep -v -i warn /tmp/m13_dl_err.$$ | tail -1 | cut -c1-300)"; sleep 30
    done
    if [ $ok = 0 ]; then echo "$ds subject $s FAILED (job error, not exclusion)"; continue; fi
    for f in $out; do
      [ -f "$f" ] || continue
      grep -q " $f\$" others.sha256 2>/dev/null || sha256sum "$f" >> others.sha256
    done
    echo "$ds subject $s done $(date -u +%T)"
  done
done
du -sh $MNE_DATA/MNE-bnci-data $MNE_DATA/MNE-braininvaders2013-data $MNE_DATA/MNE-llp-data
echo ended
