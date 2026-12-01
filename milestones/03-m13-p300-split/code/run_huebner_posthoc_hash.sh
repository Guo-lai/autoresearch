#!/bin/bash
# M13 偏离第 11 条：Huebner2017 采样数据 (.eeg/.vmrk) 事后哈希记录（只读；不读任何结果文件）
D=${DATA_DIR}/mne_data/MNE-llp-data/zenodo/5831826
OUT=${PROJECT_ROOT}/m13-p300-split/huebner_posthoc.sha256
test ! -e "$OUT" || { echo "$OUT exists; refusing to overwrite"; exit 4; }
cd ${DATA_DIR}/mne_data || exit 9
find MNE-llp-data/zenodo/5831826 -type f \( -name '*.eeg' -o -name '*.vmrk' -o -name '*.vhdr' \) | sort > /tmp/hlist.$$
echo "files: $(wc -l < /tmp/hlist.$$)"
while read -r f; do printf '%s  %s  %s\n' "$(sha256sum "$f" | cut -c1-64)" "$(stat -c %y "$f")" "$f"; done < /tmp/hlist.$$ > "$OUT.tmp" && mv "$OUT.tmp" "$OUT"
rm -f /tmp/hlist.$$
# cross-check the .vhdr lines against the frozen manifest
python3 - "$OUT" <<'PY'
import sys
frozen={}
for l in open('${PROJECT_ROOT}/m13-p300-split/others.sha256'):
    h,p=l.split(maxsplit=1); frozen[p.strip().split('mne_data/')[-1]]=h
n=bad=0
for l in open(sys.argv[1]):
    h,rest=l.split('  ',1); p=rest.rsplit('  ',1)[-1].strip()
    if p in frozen:
        n+=1; bad+= frozen[p]!=h
print('vhdr vs frozen manifest: matched', n, 'mismatched', bad)
PY
