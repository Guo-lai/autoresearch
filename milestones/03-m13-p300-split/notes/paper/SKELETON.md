# M13 论文骨架（确认集盲态下起草；结果处一律占位）

- 最少做了什么：给出标题候选、三版摘要结果句、引言与相关工作的论点清单、按冻结登记写成近成稿的 Methods、Results 的小节与图表计划、按结局分支的 Discussion 与 Limitations。
- 故意没做什么：不写任何结果数字与方向判断；不从零写成段的 Introduction / Discussion（论证结构归用户）；不核对出处原文（另有人在做，全部标「出处待核」）；不定目标刊。
- 最可能错的假设：Methods 按冻结登记 + DEVIATIONS 描述即等于实际执行；若正式运行或补跑出现登记外情形（如缺项超过停机线），Methods 的「数据」与「缺项」段需按实际改写。

---

## Title（候选，中性，不预设方向）

1. How much does epoch-level cross-validation change within-session P300 AUC? A preregistered audit across public datasets
2. Flash-level versus selection-trial-level cross-validation in P300 BCI evaluation: a preregistered multi-dataset comparison
3. Does the default MOABB split matter for P300 decoding? A preregistered within-session audit

## Abstract（占位版）

Background：P300 / ERP 被试内离线评测常用的默认做法（MOABB WithinSessionEvaluation）按单次闪烁 epoch 做随机分层 5 折，同一目标选择试次（拼写器中的一个字符）的闪烁同时进入训练与测试，相邻闪烁的截窗也相互重叠。这种划分相对按试次分组的划分会让 AUC 变化多少，尚无多数据集的统一量化。

Methods：在 {{N_DATASETS_POOLED}} 个公开 P300 数据集（{{N_SUBJECTS}} 名确认集被试）上，固定两条管线（XdawnCovariances→TangentSpace→LR；降采样→shrinkage LDA），只改变划分方式：按 epoch 随机分层 5 折（R）对比按目标选择试次分组、时间分层的 5 折（C）。主指标为每折合并 ROC-AUC，主估计量 Δ = AUC(R) − AUC(C)，数据集等权合并，分层 bootstrap 97.5% 区间（Bonferroni，两条管线），等效界 ±0.01 AUC。分析方案与代码在运行前登记并冻结（哈希封存），随机标签负对照与合成正对照用于检验流程。

Results（三个版本，揭盲后只留一个；两条管线结论不同时分别写）：
- 有实质虚高：Under the default split, within-session AUC was on average {{Q1_delta_mean}} higher than under selection-trial-grouped CV (97.5% CI {{Q1_CI}}), relative to this grouping protocol, for these datasets and pipelines; the within-trial AUC difference was {{WI_delta}} ({{WI_CI}}), {{compatible with a trial-level baseline explanation / compatible with trial-specific discriminative leakage / mechanism undetermined}}.
- 实用等效于 0：The equally weighted mean difference between the default and selection-trial-grouped splits was {{Q1_delta_mean}} (97.5% CI {{Q1_CI}}), practically equivalent to zero within ±0.01 AUC for the selected datasets{{; however, the difference depended on dataset, exceeding 0.01 on {{DS_list}}（触发异质性保护时必须加）}}.
- 不确定：The difference was {{Q1_delta_mean}} (97.5% CI {{Q1_CI}}); the data could not distinguish a substantial inflation, practical equivalence to zero, or a reverse difference.
- （另两种判定「有正向差异，量级未定」「C 实质高于 R」揭盲后若出现，按 RESULTS_TEMPLATE.md 2C / 2D 的句式写，照实报告。）

Conclusion：{{按结局分支，见 Discussion；不超出 §8 允许说的范围}}。

## 1. Introduction（要点，只列论点与所需出处）

1. P300 拼写器 / ERP-BCI 的离线算法比较大量依赖公开数据集和统一基准框架（MOABB）。需要：MOABB 基准论文 Chevallier et al. 2024, arXiv:2404.15319（出处待核）；MOABB 原始论文 Jayaram & Barachant 2018（出处待核）。
2. 默认被试内评测按 epoch 随机分层划分；P300 数据的 epoch 不是独立样本：同一试次内多次闪烁共享时间与基线，ISI 小于截窗导致相邻 epoch 截窗重叠。需要：MOABB 源码 WithinSessionEvaluation 默认 StratifiedKFold(5, shuffle=True)（本地 1.7.2 已核，写版本号）；Bianchi et al. 2022（PMID 38235475，epoch 重叠与字符归属重建，出处待核）。
3. 相邻领域已报告样本级 vs 块级交叉验证的大幅虚高，但都不是 P300：White & Power 2023 Sensors（PMID 37447926，被动 BCI，k 折相对真值最多高约 25 个百分点，已核，见 SOURCES_CHECK.md）；Schroeder et al. 2025 Front Neuroergon（n-back 等 3 个数据集，随机 K 折 − 留一块 4–15 个百分点依管线而定，已核，见 SOURCES_CHECK.md）。更一般的时间相关数据交叉验证问题：{{待补，出处待核}}。
4. 空白：未找到在多个 P300 数据集上、同一管线、只换划分方式的统一量化（三方检索，「未找到」不等于证明空白）。需要：检索策略可写进补充材料（PRIOR_ART.md）。
5. 本文贡献：事先登记、冻结代码的审计；主问题一个（Δ 的等权合并与事先判定规则）；次指标用于区分「试次层基线」与「试次特异判别信息」两类解释，只做相容性判断。
6. 论证结构归用户；上面只是论点清单，不是段落。

## 2. Related Work（要点）

- 基准框架与默认评测：MOABB（Jayaram & Barachant 2018；Chevallier et al. 2024，均出处待核）。Chevallier 2024 表 D4 的 P300 管线 AUC 相邻差（1.18–8.82 个百分点）用于说明 0.01 量级可改变排序（§6 已自核原文 PDF 文本，仍按论文阶段统一复核）。
- 交叉验证中的时间相关与泄漏：EEG / 被动 BCI 中块级 vs 样本级划分（White & Power 2023；Schroeder et al. 2025；已核，见 SOURCES_CHECK.md）；一般方法学（Varoquaux et al. 2017 NeuroImage 145:166–179，已核）。
- P300 数据集整合与 epoch 重叠：Bianchi et al. 2022（出处待核）。
- 最接近的 P300 工作：Guan, Liu, Wang 2026, arXiv:2609.10047（单数据集、字符留出，混有解码规则差异）；Yang, Liu, Wang 2026, arXiv:2609.10961（BNCI2014_009 模拟在线，不比划分）。均出处待核。
- 跨会话 / 跨被试评测比较（与本文推断范围的区别）：Eder, Xu, Grosse-Wentrup 2024 JNE（PMID 39053485，出处待核）。
- 各数据集原始论文：BNCI2014_008、BNCI2014_009、BI2013a（Congedo 2016）、BNCI2015_003（Guger et al. 2009；Reichert 2024）、Huebner2017（Hübner 2017 PLoS ONE）、Lee2019_ERP（Lee 2019 GigaScience）。均出处待核。

## 3. Methods（近成稿；方法已冻结）

### 3.1 Preregistration and freezing
分析方案（PREREGISTRATION.md）在接触任何确认集分数之前经多轮跨厂商模型复核后冻结；冻结时把登记文本与评测、划分、统计、汇总代码及全部测试文件的 sha256 写入 FROZEN.json（UTC+8 2026-11-09 00 时许）。冻结后发生的变更只追加记录于 DEVIATIONS.md（共 7 条，均写于看确认集分数之前，见 3.11）。每个数据集 subject_list 的第 1 名被试作为开发集，只用于冻结前的工程预跑（检查常数 / 非有限分数和折内类别数），不看 AUC 与臂间差；其余被试为确认集。

### 3.2 Datasets
纳入规则在冻结前按结构客观设定：MOABB 中的 P300 数据集，任务由固定长度的「目标选择试次」组成，且开发集被试每个会话在剔除未通过试次断言（3.3）的 run 后仍有 ≥ 5 个试次。据此纳入 6 个数据集：BNCI2014_008（8 人 × 1 会话；每试次 120 闪、目标 20）、BNCI2014_009（10 人 × 3 个 MOABB 会话；96 闪、目标 16）、BI2013a（24 人，只用非自适应训练会话；96 闪、目标 16；试次为一次目标选择，不是字符拼写）、BNCI2015_003（10 人 × 1 会话，两个 run 合并评测；540 闪、目标 15）、Huebner2017（13 人 × 3 个会话，每会话 9 个 run；68 闪、目标 16；MOABB 标签来自任务标记真值）、Lee2019_ERP（54 人 × 2 个会话，每会话合并离线训练与在线测试阶段；60 闪、目标 10）。EPFLP300 与 BI2012/2014/2015 系列因非字符结构不纳入。会话、run 的定义均按 MOABB 口径。Lee2019_ERP 按会话逐次加载以控制内存，只改变加载次数，每个 run 仍各自滤波截窗。

### 3.3 Recovery of selection trials and structural assertions
评测单位为 MOABB 会话（与默认评测一致，合并该会话全部 run）。在每个 run 内，事件按时间排序，试次编号 = floor(闪烁序号 / N)；不同 run 的试次编号不重叠。每个 run 须同时通过三条断言，否则整个 run 排除并记录原因：(A) 闪烁数为 N 的整数倍；(B) 每个试次边界处的间隔 > max(2.5 × ISI 中位数, 1.0 s)；(C) 每个试次的目标闪烁数等于该数据集的规定整数。三者同时成立可防止中途丢失一个 epoch 后的分组错位。剔除后会话试次 < 5 则会话排除，被试全部会话排除则被试剔除。某数据集确认集有效被试 < 5 时不进主合并、只单独报告；进入主合并的数据集 < 3 时不出主结论。同一会话内 run 的时间顺序按 run 名开头的整数排列。

### 3.4 Evaluation arms
同一会话、同一管线下比较以下划分；每臂用划分种子 0–4 各做一次 5 折并取平均。
- R：StratifiedKFold(5, shuffle=True, random_state=seed)，按 epoch，即 MOABB 默认。
- C：按试次分组、时间分层的 5 折——试次按时间顺序每连续 5 个为一块，块内随机一一分到 5 折；尾块 r < 5 个试次随机分到 r 个不同的折。多 run 会话的块可跨 run 边界。BNCI2014_009 每会话 6 个试次，尾块不对称（4 折训 5 测 1、1 折训 4 测 2），另以 3 折敏感性分析（R3、C3 同时改为 3 折）对照。
- RG（次）：R 的训练集剔除与任一测试 epoch 截窗重叠（起点距离 < 截窗长度）的 epoch。
- Rm（次）：与 RG 同种子同折、复用 R 的测试集，训练集随机剔除到与 RG 该折正、负例数分别相等，作为 RG 的样本量对照。RG 某折训练集某类 < 10 时该折不拟合，该会话的 RG、Rm 记为无值，只从该次分析排除。
所有有参数的步骤只在每折训练集上拟合。R 与 C 训练量相同，但测试折的试次组成不同（R 每折覆盖全部试次，C 每折约 1/5），因此 R − C 是「相对这一 C 协议」的 AUC 增量。

### 3.5 Pipelines and preprocessing
P1：XdawnCovariances(nfilter=4, estimator="lwf", classes=[Target]) → TangentSpace → LogisticRegression(C=1.0)。P2：降采样至约 32 Hz 后拉平 → StandardScaler → LDA(solver="lsqr", shrinkage="auto")。参数固定、不调。预处理用 MOABB P300 范式默认（1–24 Hz 带通，截窗与采样率用数据集默认；表 {{T_window}} 列出各数据集截窗长度、采样率与 ISI 中位数）。软件版本：mne 1.13.2、moabb 1.7.2、scikit-learn 1.9.1、pyriemann 0.12；正式运行时版本不一致即判作业错误。

### 3.6 Metrics
主指标为每折测试集的合并 ROC-AUC（MOABB 口径），依次在折、种子、会话上平均，每被试得到一个 AUC；主估计量 Δ = AUC(R) − AUC(C)，每被试一个值。次指标为试次内 AUC：在每个「测试折 × 试次」格内计算 AUC（格内两类都有才算），所有格等权平均；R 的格只含该试次约 1/5 的闪烁，C 的格是完整试次，两者精度不同。时间邻近剔除效应定义为 AUC(Rm) − AUC(RG)；因为它同时改变训练样本的时间距离与试次覆盖，且滤波的跨边界影响不因去重消除，不称纯窗口重叠效应。

### 3.7 Statistical analysis
每个数据集先求被试均值，再对数据集等权平均。区间来自按数据集分层、在被试层有放回重抽的 bootstrap（10000 次，种子 20261108），每个数据集的重抽离差乘 √(n/(n−1)) 校正小样本偏窄。两条管线各判一次，各用双侧 97.5% 区间（Bonferroni，m = 2）。判定规则互斥且穷尽：L > 0.01 为「有实质虚高」；L > −0.01 且 U < 0.01 为「虚高可忽略」；0 < L ≤ 0.01 且 U ≥ 0.01 为「有正向差异，量级未定」；U < −0.01 为「C 实质高于 R」；其余为「不确定」。等效界 0.01 AUC 是事先选定的实际重要性阈值：MOABB 基准中 P300 管线相邻排序的差多在 1–2 个百分点。每个数据集另报均值、97.5% 区间与同一判定，单数据集区间的重抽离差再乘 t(n−1, 0.9875)/z(0.9875)；合并判定不是「有实质虚高」而某数据集是时，结论须写为「虚高依赖数据集」。次分析（试次内 Δ、Rm − RG、BNCI2014_009 三折敏感性）为探索性，只报均值与 97.5% 区间、不套判定；某数据集该项有值被试 < 5 时不进该项合并，2–4 人只报单数据集区间，1 人只留点估计。

### 3.8 Controls
负对照：在确认集全部被试的真实数据上，把每会话标签换成独立 Bernoulli（该会话目标率）随机标签，独立抽取 5 次（第 r 次用划分种子 r），只跑 R 与 C 两臂、两条管线；不满足每折训练每类 ≥ 10、测试两类都有、正例数在 [5, n−5] 的抽样重抽。判据（两条管线、各主合并数据集之间为「或」）：合并点估计 |Δ| > 0.01 或任一臂 AUC 偏离 0.5 超过 0.02，或任一主合并数据集点估计 |Δ| > 0.02 或任一臂偏离 0.5 超过 0.03，即判「对照异常」，须先排查；查不到软件错误时主结果照报并在结论开头标明。正对照：合成数据 x = y·(a·T0 + b·T_c) + B_c + 噪声，覆盖纯零、试次特异目标模板、仅有与标签无关的试次基线三种情形；预期分别为两指标 Δ ≈ 0、两指标 R > C、合并 R > C 而试次内 ≈ 0；把 C 划分替换为 R 后三种情形均 ≈ 0（变异检验），在揭盲前已通过。这只说明划分与指标能区分两类机制，不说明真实数据中哪种占主导。

### 3.9 Pre-run gate
冻结后、提交正式作业前，完成全部确认集输入的下载与 sha256 核对、对每个 run 的断言 A–C 结构核对，并把最终数据清单、输入文件身份、结构核对报告、FROZEN.json 与声明缺失清单的哈希封存进 PRERUN.json；正式作业在禁网条件下运行，启动时核对 PRERUN.json。该前门只看结构，不看分数。

### 3.10 Replication
另一家按登记独立重写的实现（BNCI 三个数据集在 WSL，BI2013a、Huebner2017、Lee2019_ERP 抽样在 Modal）重跑 {{复现范围}}；复现执行方是否看过确认集分数无法确认（DEVIATIONS 第 10 条），不称盲复现。Lee2019_ERP 抽样 10 名被试（2, 5, 10, 13, 20, 25, 29, 33, 41, 54），任一未通过筛查则扩到 Lee 确认集全部 53 人。筛查判据：DEVIATIONS 第 8 条（开发被试校准得 τ；结构项 + τ 内数值项；写于复现启动后、看任何结果前，放宽了原「超出四舍五入」标准）。正式运行缺失的被试记「正式缺失、不比」。环境差异（硬件、内存上限、镜像、数值库、数据来源）在结果中逐项列出。

### 3.11 Deviations and missing data
冻结后共记录 11 条偏离，均在看确认集分数之前写定：前 4 条只涉及运行驱动与数据下载；第 5 条为前门发现 BNCI2015_003 混有两种刺激设置，按冻结规则排除被试 3–10，该数据集降为只单独报告；第 6、7 条规定正式运行中作业错误缺项的补跑预算（每项累计 ≤ 9 次）、缺失清单、停机线（> 3 名被试则不出主结论）与一次事先固定的 runner 内存上限调整（8 → 10 GiB）；第 8–11 条只涉复现：改到 Modal 与筛查容差、运行中启动层被改（事后披露）、执行方盲态无法确认致 Huebner2017 六人缺失、三项改后配置的可比性核验与 Huebner2017 输入哈希只覆盖头文件。最终缺失：{{MISSING_FINAL}}。

## 4. Results（小节结构与图表计划；不读内容）

4.1 Inclusion and exclusions — 表 1：各数据集确认集被试数、排除的 run / 会话及原因、缺失被试。来源：PRERUN.json 封存的结构核对报告、formal/missing_postrun.json、formal/attempts_postrun.tsv。
4.2 Negative and positive controls — 表 2：负对照合并与单数据集点估计（两管线 × 两臂）。来源：aggregate.py 输出 JSON 的对照字段（文件名 {{AGG_OUT}}）。正对照引用 tests_controls.py 揭盲前的运行记录。
4.3 Primary outcome — 图 1：每条管线一幅森林图，行为各数据集（单数据集 Δ 与 t/z 校正 97.5% 区间，标是否进主合并）加一行等权合并，竖线标 0 与 ±0.01。来源：aggregate 输出 JSON。图 2：被试级 AUC(R) 对 AUC(C) 散点（每数据集一色，对角线），来源：formal/ 下单被试结果文件。
4.4 Within-trial AUC — 图 3：与图 1 同格式的试次内 R − C 森林图（不画判定区间带）。来源：aggregate 输出 JSON 的 secondary 字段。
4.5 Temporal-proximity removal (Rm − RG) — 表 3：覆盖的数据集、无值会话数、均值与区间。来源同上。
4.6 BNCI2014_009 3-fold sensitivity — 表 4 或并入图 1 的附加行。来源同上。
4.7 Training-set size and test-fold composition — 补充表：每臂平均训练集大小与测试折平均试次数。来源：单被试结果文件。
4.8 Replication comparison — 表 5：比对被试、四类复现状态与容差检查、环境差异表。来源：复现方的比对文件（路径 {{待定}}）。
补充材料：截窗表（登记 §5）、偏离全文、登记全文与 FROZEN / PRERUN 哈希。

## 5. Discussion（按结局分支的要点；揭盲后只留成立的分支）

### 5A 有实质虚高
- 要点：默认划分下被试内 AUC 在所选数据集与管线上平均高约 {{X}} 点（相对这一分组协议）；量级与 0.01 阈值、与基准中管线间差的关系；试次内 Δ 对应的「相容」解释（试次层基线 / 试次特异判别信息泄漏 / 机制未定）及其对同步拼写器「试次内排序选目标」用途的含义。
- 允许声称：§8 原文那句及「相对这一分组协议」；机制只说「与…相容」，两种机制可同时存在。
- 不允许声称：跨会话或在线拼写也受影响；证明了机制；把合并 Δ 拆成两部分；认证或否定 MOABB 全部 P300 结果；推广到所选数据集以外。

### 5B 虚高可忽略
- 要点：所选数据集的等权平均差异实用等效于 0（±0.01）；若触发异质性保护，主述改为「虚高依赖数据集，在 X 上 > 0.01」。
- 允许声称：§8 原文那句。
- 不允许声称：推广到更长窗 / 更短 ISI 的数据集；认证了 MOABB 全部 P300 结果；在异质性保护触发时笼统说无实质偏差。

### 5C 有正向差异但量级未定 / 不确定 / C 实质高于 R
- 要点：照实报告区间与判定；讨论可能的原因只能作为「看过结果后的分析」并单列。
- 允许声称：区间本身所支持的内容（RESULTS_TEMPLATE.md 2C–2E 的贴合句式）。
- 不允许声称：「趋势」「接近显著」；为追某一方向加跑数据集（加数据集须作为新登记）。

### 各分支共通
- Lee2019_ERP 与 BNCI2015_003 的会话合并了离线训练与在线测试阶段：其 Δ 只说「MOABB 默认评测口径下的差」，不说原论文的在线系统有泄漏；两阶段的状态与基线差异可以进入合并 AUC 的 R − C（§8）。
- Rm − RG 只覆盖去重叠后训练集仍够的数据集，不外推到更高密度的范式（§8）。
- 与相邻领域块级 CV 虚高（被动 BCI：White & Power 最多约 25 点、Schroeder 随机 − 留块 4–15 点依管线而定，已核）的量级比较只作背景，不作同口径比较。
- 对实践者的建议（若写）须限于本审计的推断范围：报告被试内 P300 结果时注明划分单位。

## 6. Limitations

- 故意不做（登记 §0）：字符识别率；跨会话 / 跨被试；深度模型；按时间分块；短窗零重叠对照。
- 推断范围是固定效应：结论针对所选数据集组合的等权平均，不含「换一批数据集」的不确定性。
- R − C 不能全部认定为泄漏：两臂测试折的试次组成不同；试次内 AUC 只能说明与某解释相容，不能单独识别机制（合成对照已显示与标签无关的试次基线也能造成合并 AUC 的 R > C）。
- 合并阶段数据集（Lee2019_ERP、BNCI2015_003）：每折混有离线与在线两个阶段，AUC(C) 不代表原协议的跨阶段在线泛化。
- BNCI2015_003：数据集混有两种刺激设置，按冻结规则只保留被试 1–2 的设置，确认集有效被试 1 人、只单独报告；不做去重叠拆分（起点间隔 0.078 s，RG 训练集几乎清空）；按 180 闪 / 目标 30 纳入其余 8 人属看过结构后的改动，未做。
- 被试缺项：{{MISSING_FINAL}}；缺失与资源需求有关，可能与数据特征相关，不能声称随机缺失。
- 未逐一核对 MOABB 的 epoch 数与原始事件数（断言 A–C 只能间接防止错位）。
- BNCI2014_009 的 C 臂尾块不对称（单试次测试折）。
- 负对照单数据集门的阈值为启发式估计，没有校准证据。
- 「冻结后到揭盲前未看分数」是执行方声明，可佐证的只有提交号与时间顺序。
- 复现（不称盲复现：执行方盲态无法确认，DEVIATIONS 第 10 条）的环境与正式运行不同（Modal / WSL vs ar-runner），运行中启动层被改（第 9 条），Huebner2017 只覆盖 6/12、输入哈希只覆盖头文件（第 10、11 条），见结果页第 6、7 节。

## 7. Target journal

待定，进论文阶段前定。
