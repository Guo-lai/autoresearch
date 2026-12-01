你是跨厂商审稿人（不是执行方），只读审查一份 BCI 审计的事先登记与实现，冻结前最后一道关。用中文回答。

目录：<PROJECT_ROOT>/m11-a3-shuffle-vs-block/
请读：PREREGISTRATION.md（登记，权威）、audit.py（实验）、stats.py（统计与完整性）、tests_cv.py、tests_stats.py、loader_check.py；立项页 ../m10-candidates/A3_DECISION.md；独立盘点 ../m10-candidates/a3_structure_out.txt（只按需 grep，文件很大）。
测试与预跑的原样输出在 logs/（tests_cv.txt、tests_stats.txt、loader_check.txt、prerun_flags.json；若某个尚不存在就说明未见）。dev_results/ 是开发集结果，**不要读其中的 AUC/BA 数值，也不要在回答里报告任何分数**；只可用 `python3 stats.py --prerun dev_results` 这类只输出工程标记的命令。
可以运行只读命令；跑 Python 时先 `cd` 到该目录并 `. ./env.sh` 再用 `$PY`，加 `timeout 300`，并设 PYTHONDONTWRITEBYTECODE=1。不要访问 Hinss2021、cogbci、任何 resources/final；不要联网下载数据。

请逐条找问题，重点：
1. 设计：打乱 k 折 vs 按记录顺序分块 k 折（同 k、同训练量）这个比较能否支持登记里的解读边界；N-seg（伪标签=每块前后半）与 N-perm 两个负对照的逻辑与可解释范围；等效界 ±0.02 与结局 A–F 判定规则是否互斥且完备、有无漏洞或可被事后操纵之处。
2. 实现与登记是否逐项一致：MOABB 预处理路径、BNCI2014_004 GDF 读取（32766 run 恢复、E 会话 783 标签绑定、时窗含端点、样本 = POS−1）、协方差只用试次内数据、各臂种子、打分（每折 AUC 平均、跳过单类测试折）、末块前向口径。
3. 是否存在任何泄漏或让两种 CV 不对称的实现细节（例如预处理、协方差、拟合参考点、分层导致的类别平衡差异、Lee 块内类别不平衡对 AUC 的影响）。
4. stats.py 完整性校验是否能挡住：缺被试、缺会话、错哈希、错参数、标签/分块与盘点不符、非有限、未定义折、缺负对照重复；把「缺文件」当排除的路径是否存在；Holm/TOST/BCa 计算是否正确；结局分类代码是否与登记表一致。
5. 测试是否真能抓到错误（变异检验是否有效）；合成漂移测试的门槛是否合理。

输出格式：
- 结论：PASS / PASS-WITH-FIXES / FAIL
- 阻断（必须冻结前改）：编号列出，每条给文件:行号、问题、建议改法
- 建议（不阻断）
- 你实际运行的命令与原样输出摘要
