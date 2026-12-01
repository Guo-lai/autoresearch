你是跨厂商审稿人（不是执行方），只读审查一份已完成的 BCI 审计结果。用中文回答。

目录：<PROJECT_ROOT>/m11-a3-shuffle-vs-block/
登记（已冻结，权威）：PREREGISTRATION.md。结果页：RESULTS.md；表：RESULTS_TABLES.md；统计输出：stats.json；原始逐被试结果：results/{lee,bnci1,bnci4}_s*.json（每会话 sessions[i].pipelines[流程] 下有 shuffled[10]、matched[10]、block、nseg、nperm，每个 CV 有 auc、ba 和逐折 folds）。

任务一（盲复现，必做）：**不要读 stats.py 和 make_tables.py**，按登记自己写代码，从 results/lee_s5..s54.json 重算两条流程（CSP+LDA、TS+LR）的确认性数字：每会话 Δ = mean(shuffled[r].auc) − block.auc，被试取两会话平均，n=50；均值、SD、双侧单样本 t 的 p、TOST ±0.02（两单侧取大）、单侧 SUP（H0: Δ≤0.02），三个家族各对两流程 Holm；按登记结局表归类。再重算 BA 口径 Δ、R−M、M−K（AUC 与 BA）的被试均值，以及 N-seg 打乱臂均值。与 stats.json 对比，列出逐项是否一致（到小数点后 4 位）。可以运行只读命令：先 `cd` 到目录、`. ./env.sh`，用 `$PY`，加 `timeout 600`；把你的代码和原样输出放进回答。
任务二：核对 RESULTS.md 每个数字与 stats.json / RESULTS_TABLES.md 是否一致；结论与解读是否超出登记允许的边界（尤其「怎么读」第 2、3 条的机制解释、与被动 BCI 文献的对照、对 MOABB 数字的含义），事后内容是否都标了事后；RESULTS.md 里关于 N-seg 分块臂恒为 0.5 的对称性解释是否正确。
不要访问 Hinss2021、cogbci、任何 resources/final；不要联网；不要写文件或看板。

输出：结论 PASS / PASS-WITH-FIXES / FAIL；盲复现逐项对照表；必须改的措辞或错误（文件:行号）；建议。
