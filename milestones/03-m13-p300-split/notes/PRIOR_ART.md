# M13 查重结论（2026-11-08，Docker Claude 自迭代）

结论：选候选①——**P300/ERP 被试内离线评测中，按单次闪烁 epoch 随机分层划分（MOABB WithinSessionEvaluation 默认）相对按字符 / 按 run 分组划分，单 epoch AUC 与字符识别率虚高多少（多数据集统一协议）**。依据类别：文献检索（三方独立）+ 本地源码核实；「未找到同题」只算没找到，不算证明空白。

## 三方查重
- agy argon <run-id>（①②）、WSL Codex <run-id>（①独立）、本轮 Europe PMC 检索（P300 AND cross-validation/leakage AND speller AND character/block/run AND overestimat*/inflat*，29 条，标题逐条看过）：均未找到多数据集统一量化 epoch 随机划分 vs 字符/run 分组差值的工作。
- 最接近（自核：arXiv 页元数据 / Europe PMC 摘要）：
  - Chevallier 等 2024，arXiv:2404.15319（MOABB 基准，36 数据集含 15 个 P300）：用随机分层 5 折，未报两种划分差值。标题作者已核。
  - White & Power 2023，Sensors，PMID 37447926：被动 BCI（阅读/听/静息三类任务，预分析用 SEED、DEAP）里 k 折 CV 相对真值最多高约 25 个百分点、块级 CV 最多低约 11 点；非 P300。摘要原句 11-09 子代理经 Europe PMC 核（paper/SOURCES_CHECK.md）。
  - Schroeder 等 2025，Front Neuroergon（n-back，被动 BCI）：3 个数据集 74 人；按全文表 2 均值，随机 K 折 − 留一块 4.3–15.4 个百分点，依管线而定（仅 FBCSP 约 15）；摘要的 12.7%/30.4% 是相对伪在线方案的 95% 区间上界；非 P300（11-09 子代理经 PMC 全文核）。
  - Bianchi 等 2022，PMID 38235475：合并 12 个 P300 拼写器数据集，指出 ISI 小于截窗导致 epoch 重叠、字符归属需重建；不做分类。摘要已核。
  - Guan、Liu、Wang 2026，arXiv:2609.10047：单个自采数据集，字符留出 vs 训练内差很大，但混有解码规则差异，非纯对照。标题作者已核。
  - Yang、Liu、Wang 2026，arXiv:2609.10961：BNCI2014_009 上按字符序列重组做模拟在线；不比划分。标题作者已核。
- 源码（探索性事实，本地 MOABB 1.7.2 + Codex 查 develop 分支）：WithinSessionEvaluation 默认 StratifiedKFold(5, shuffle=True)，groups=None 时按 epoch 划分。

## 其余候选
- ⑤ 深度模型 vs 黎曼跨会话：Eder、Xu、Grosse-Wentrup 2024 JNE（PMID 39053485，摘要已核）已在 MOABB 上做会话内 / 跨会话 / 跨被试比较。**淘汰**。
- ③ MI 数据增强：Rommel 2022 已做系统比较（MI 只 1 个数据集）。部分空白，效应可能小。备选。
- ④ 非嵌套选择：方法学上早有定论（Varma & Simon 2006；Varoquaux et al. 2017 NeuroImage 145:166–179；Hosseini 2020），审计增量小。备选靠后。
- ② SSVEP ITR 口径：Yuan 2013 已点名；多数据集统一量化未见。第二候选。

## 结构核对（本轮，不看分类结果）
- BNCI2014_008 被试 1、2：MOABB 只给 1 个 run；4200 次闪烁，按 >1 s 停顿切出 35 段×120 次 = 35 个字符，可干净恢复；ISI 0.25 s、截窗 1.0 s → 相邻 epoch 重叠约 4 倍。其余数据集见 runner 任务 m13-structure 的 structure_out.json。

## 执行方事先预测（交用户 / 另一家模型事后对照，执行方不给自己打分）
epoch 随机划分相对按字符分组：单 epoch AUC 虚高 0.01–0.05（重叠窗口 + 同字符内慢漂移），字符识别率虚高更大但方向依数据集；按 run 分组再多降一些。依据：领域判断，未核实。
