你是跨厂商审稿人（不是执行方），只读复审一份 BCI 审计的事先登记与实现，冻结前第二轮。用中文回答。

目录：<PROJECT_ROOT>/m11-a3-shuffle-vs-block/
上一轮你的意见：reviews/r1-codex-answer.md（结论 FAIL，4 条阻断）。另一家（agy）的意见摘要：reviews/r1-agy-README.md。
本轮执行方已改：PREREGISTRATION.md（v2，文末有逐条意见对照表）、audit.py、stats.py、tests_cv.py、tests_stats.py、loader_check.py、env.sh。
原样输出：logs/tests_cv.txt、logs/tests_stats.txt、logs/loader_check.txt（及 .err）、logs/prerun_flags.json、logs/dev_lee.log。若某个尚不存在就说明未见。
dev_results/ 是开发集结果，**不要读其中的 AUC/BA 数值，也不要在回答里报告任何分数**；只可用 `python3 stats.py --prerun dev_results` 这类只输出工程标记的命令（注意它会覆盖写 logs/prerun_flags.json——只读沙箱下写不了也没关系，看 stdout 即可）。
可以运行只读命令；跑 Python 时先 `cd` 到该目录并 `. ./env.sh` 再用 `$PY`，加 `timeout 600`。不要访问 Hinss2021、cogbci、任何 resources/final；不要联网下载数据；不要写看板。

请：
1. 逐条核对你上一轮 4 条阻断是否已真正解决（看代码，不只看对照表），可以再用合成反例调用 check_result 验证。
2. 审新增的 M 匹配打乱臂（audit.matched_folds）与 R−M / M−K 分解的实现和解读边界；N-seg 穷举实现（nseg_configs）；结局表与 stats.confirm 的代码是否逐条一致（优先级、B−、invalid 家族处理、三个 Holm 家族）。
3. 读取核对结果：BNCI2014_004 每会话提示样本与盘点原始事件位置的固定偏移是多少、是否全被试一致；会话名/时窗是否通过。
4. 还有没有会让结论不可信的新问题。

输出格式：
- 结论：PASS / PASS-WITH-FIXES / FAIL（PASS-WITH-FIXES 时说明哪些必须冻结前改，哪些可冻结后作为局限写进结果）
- 阻断：编号，文件:行号、问题、建议改法
- 建议（不阻断）
- 你实际运行的命令与原样输出摘要
