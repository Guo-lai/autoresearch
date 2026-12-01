#!/bin/bash
# M15 正式运行：ds004117 确认集（登记 v1.9 第 2、9b 节 + DEVIATIONS 第 2 条 v1.10 重跑；runner 用；绝对路径，单线程 BLAS）
# 前门：FROZEN_v1.10.json 存在且冻结文件哈希全部一致；本地数据对 admission/ds004117.sha256 全部核对。
# 主分析 21 人各 ses-01，敏感性另跑 sub-010 去 run-1、sub-022 去 run-4。只写会话结果文件，不汇总、不打印分数。
# 系统错误（进程被杀、无输出文件）每项最多再试 2 次，逐次记 formal_v110/attempts.tsv；每次尝试的 stderr 单独成文件（RUNBOOK 已知坑：stderr 每次重开）。
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
M=${PROJECT_ROOT}/m15-load-vs-drift
PY=${RUNNER_DIR}/venvs/eeg/bin/python
DATA=${DATA_DIR}/openneuro
cd "$M" || exit 9
test -f FROZEN_v1.10.json || { echo "FROZEN_v1.10.json missing: not frozen"; exit 3; }
"$PY" - <<'P' || exit 4
import json, hashlib, sys
d = json.load(open("FROZEN_v1.10.json"))
bad = [f for f, h in d["sha256"].items() if hashlib.sha256(open(f, "rb").read()).hexdigest() != h]
if bad: sys.exit(f"frozen file hash mismatch: {bad}")
print("frozen files ok:", len(d["sha256"]))
P
(cd "$DATA" && sha256sum --quiet -c "$M/admission/ds004117.sha256") || { echo "ds004117 data hash check failed"; exit 5; }
echo "ds004117 data hashes ok: $(wc -l < admission/ds004117.sha256) files"
OUT="$M/formal_v110"; mkdir -p "$OUT/ds004117"
mkdir -p "$OUT/stderr"; A="$OUT/attempts.tsv"; test -f "$A" || printf 'utc\tdataset\tsubject\tsession\tdrop_run\tattempt\trc\tfile_written\n' > "$A"
SUBS=$("$PY" -c 'import json;print(" ".join(json.load(open("SUBJECT_LISTS.json"))["ds004117"]["confirm"]))')
job() { # sub drop
  local sub=$1 drop=$2 f extra=()
  if [ -n "$drop" ]; then f="$OUT/ds004117/${sub}_ses-01_drop-run-${drop}.json"; extra=(--drop-run "$drop"); else f="$OUT/ds004117/${sub}_ses-01.json"; fi
  for n in 1 2 3; do
    "$PY" formal.py run ds004117 "$sub" ses-01 "$DATA/ds004117" "$OUT" "${extra[@]}" > /dev/null 2> "$OUT/stderr/${sub}_${drop:-main}_try${n}.log"; rc=$?
    w=$([ -f "$f" ] && echo 1 || echo 0)
    printf '%s\tds004117\t%s\tses-01\t%s\t%s\t%s\t%s\n' "$(date -u +%FT%TZ)" "$sub" "${drop:-}" "$n" "$rc" "$w" >> "$A"
    [ "$w" = 1 ] && return 0
  done
  echo "FAILED $sub drop=${drop:-none}"; return 1
}
fail=0
for s in $SUBS; do job "$s" "" || fail=1; echo "done $s"; done
job sub-010 1 || fail=1; job sub-022 4 || fail=1
"$PY" -c "
import json,glob,collections
c=collections.Counter(json.load(open(p))['status'] for p in glob.glob('$OUT/ds004117/*.json'))
print('status counts', dict(c))"
exit $fail
