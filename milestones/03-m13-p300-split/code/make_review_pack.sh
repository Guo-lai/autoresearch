#!/usr/bin/env bash
# M13 揭盲后跨厂商复核的材料包。只读，输出到标准输出。**只在揭盲后用**：本脚本不保证输出不含确认集分数，确盲期间不要跑。
# （11-09 19:4x UTC+8：容器 Codex 两轮判「确盲期输出边界」不可证，按 RUNBOOK 同类问题连续两轮即换做法——放弃揭盲前用途。
#   冻结哈希核对只防误改，不防同时改文件和清单；可信锚点是 git 提交 24e9a26 里的 FROZEN.json，复核方须对照。）
# 不带参数：冻结材料（登记、偏离记录、冻结哈希核对、前门记录、job_errors、提交清单）。
# 带 --with-results <汇总结果文件>：另附汇总结果原文。
# 先做全部校验、输出先写临时文件，任一步失败退出非 0 且不输出材料：2 参数错 / 3 冻结哈希不一致或清单坏 / 4 文件缺失。
set -uo pipefail
D=${PROJECT_ROOT}/m13-p300-split
cd "$D" || exit 9
RES=""
if [ $# -eq 2 ] && [ "$1" = "--with-results" ]; then RES="$2"; [ -f "$RES" ] || { echo "结果文件不存在: $RES" >&2; exit 2; }
elif [ $# -ne 0 ]; then echo "用法: make_review_pack.sh [--with-results <结果文件>]" >&2; exit 2; fi

FILES=(PREREGISTRATION.md DEVIATIONS.md FROZEN.json prerun/PRERUN.json formal/RUN_IDENTITY.json formal/job_errors.tsv)
for f in "${FILES[@]}"; do [ -f "$f" ] || { echo "缺文件: $f" >&2; exit 4; }; done

LIST=$(python3 -c '
import json, sys
d = json.load(open("FROZEN.json"))["sha256"]
if not isinstance(d, dict) or not d: sys.exit("FROZEN.json sha256 为空或不是对象")
for k in ("PREREGISTRATION.md", "audit.py", "aggregate.py"):
    if k not in d: sys.exit("FROZEN.json 缺必需条目 " + k)
for k, v in d.items():
    if "\t" in k or "\n" in k or k.startswith("/") or ".." in k.split("/"): sys.exit("FROZEN.json 路径不合法 " + repr(k))
    print(k + "\t" + v)
') || { echo "冻结清单读不了，材料包作废" >&2; exit 3; }

OUT=$(mktemp) || exit 9
trap 'rm -f "$OUT"' EXIT
bad=0
{
  echo "# M13 复核材料包（生成于 $(date -u +%FT%TZ)）"
  echo
  echo "## 冻结哈希核对（FROZEN.json 对现文件）"
  while IFS=$'\t' read -r f h; do
    now=$(sha256sum "$f" 2>/dev/null | cut -d' ' -f1)
    if [ -n "$now" ] && [ "$now" = "$h" ]; then echo "OK   $f"; else echo "DIFF $f 冻结=$h 现=${now:-缺失}"; fi
  done <<< "$LIST"
  for f in "${FILES[@]}"; do
    printf '\n===== 文件 %s（原样）=====\n' "$f"
    cat "$f" || exit 4
    printf '\n===== 文件 %s 结束 =====\n' "$f"
  done
  printf '\n## 本目录提交记录\n'
  git -C "$D" log --oneline -n 60 -- . || { echo "git 提交记录读不了，材料包作废" >&2; exit 4; }
  if [ -n "$RES" ]; then
    printf '\n===== 汇总结果 %s（原样）=====\n' "$RES"; cat "$RES" || exit 4; printf '\n===== 汇总结果结束 =====\n'
  fi
} > "$OUT" || { echo "拼材料出错，材料包作废" >&2; exit 4; }
grep -q '^DIFF ' "$OUT" && bad=1
[ $bad = 0 ] || { grep '^DIFF ' "$OUT" >&2; echo "冻结哈希不一致，材料包作废" >&2; exit 3; }
cat "$OUT"
