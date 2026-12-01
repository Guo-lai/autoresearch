codex
**结论：PASS-WITH-FIXES。当前还不能冻结。**

核心 CV 实现和确认性判定已通过本轮复核；冻结前仍须完成四人开发预跑，并补齐登记要求的 BA 分解输出。未读取开发集 AUC/BA 数值，未访问禁用数据，未修改文件或看板。

**上一轮四条阻断的核对**

| 上轮阻断 | 本轮结果 |
|---|---|
| 1．BNCI004 错把首段一律当 EOG | **已解决。** [audit.py:107](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/audit.py:107) 按含提示的 32766 段恢复 run，保留首段正式试次；现有全被试读取日志通过。 |
| 2．完整性检查只信汇总字段 | **已解决。** [stats.py:76](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:76) 核对逐折指标、测试索引划分、人数、类别计数、分块顺序及汇总均值。三个原反例重测均被拒绝。 |
| 3．预跑缺人仍成功、标记不全 | **代码已解决，验收未完成。** 当前验证器要求四人齐全、当前代码哈希，并按流程×臂统计工程标记；实际运行因缺被试 3 失败。 |
| 4．负对照解释超出识别能力 | **主要问题已解决。** 已删除对 Δ 的定量归因和二元通过判定；N-perm 的解释也已收紧。“偏宽松上限”仍建议进一步改措辞，见下。 |

**阻断：必须冻结前完成**

1. **四人开发预跑尚未完成，现有标记文件不能作为验收证据。**

   位置：[stats.py:325](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:325)、[logs/prerun_flags.json:1](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/logs/prerun_flags.json:1)、[logs/dev_lee.log:10](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/logs/dev_lee.log:10)。

   当前 `--prerun` 实际报：
   ```text
   Incomplete: missing lee_s3.json
   ```
   现有 `prerun_flags.json` 虽列出 1–4，却仍是旧版汇总字段，没有当前代码输出的 `audit_sha256` 和流程×臂标记；`dev_lee.log` 只见被试 1、2 完成。因此不能据它声称本轮四人验收通过。

   **建议改法：**补齐当前版本产生的四人全臂结果，重新运行当前 `--prerun`，保存成功退出的原样输出及新版标记文件。无需查看分数。

2. **登记要求 BA 的两项分解，实现漏掉 R−M。**

   位置：[PREREGISTRATION.md:72](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/PREREGISTRATION.md:72)、[stats.py:181](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:181)。

   登记要求 R−M、M−K“及其 BA 口径”；代码计算了 `Rba`、`Mba`，但只返回 `d_time_ba`，没有 `d_strat_ba`。实际合成调用确认：
   ```text
   d_strat_ba present: False
   ```

   **建议改法：**返回 `d_strat_ba=Rba-Mba`；补一个检查，验证 AUC、BA 两种口径均满足两项分解之和等于总差。现有 `describe` 会自动汇总新增字段。

**新增设计与判定核对**

- **M 匹配打乱臂实现正确。** `matched_folds` 分别随机排列两类试次池，按各原始块的类别人数依次分配，得到覆盖全会话、互不重叠、逐折大小和类别人数匹配 K 的划分；训练集使用测试集补集，因此训练人数与类别人数也匹配。等长及不等长合成检查均通过。
- **AUC 分解及聚合顺序正确。** 每个种子先平均各折，再平均种子；会话内计算 R−M、M−K，随后平均会话和被试。分解是代数恒等式。M−K 应解释为“固定折大小和类别人数时，随机划分与连续分块的估计差”，不能进一步认定为相邻试次泄漏的净贡献。有限种子也带来随机化误差。
- **N-seg 枚举实现正确。** [audit.py:154](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/audit.py:154) 固定块 0，枚举其余方向的二进制编码；空间超过上限时无放回抽取。组合随机源包含数据集、被试和会话，两条流程共用组合。现有数据块长均为偶数，半块划分没有余数问题。
- **结局表与 `confirm` 一致。** [stats.py:214](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:214) 按 A、B+、C、B−、E、D、F 顺序判定；B− 优先于 E。任一流程检验无效，两条流程均为 invalid。H、TOST、SUP 分别组成两个流程的 Holm 家族；TOST 先取两个单侧 p 的较大者。BCa 不参与分类。独立调用 SciPy 检验接口核对三个家族，结果一致。

**读取核对结果**

指定的六类日志均存在，没有“未见”的文件。

- **BNCI2014_004：**9 名被试、45 个会话，`cue_samples − inventory.samples` 全部为 **0 个样本**，全被试、全会话一致。盘点脚本 [a3_structure.py:73](<PROJECT_ROOT>/m10-candidates/a3_structure.py:73) 已把原始 POS 减一，因此相对于未转换的 GDF POS，加载器采用的是 **POS−1**；这与日志偏移为零并不矛盾。
- **会话名全部通过：**BNCI001 为 `0train/1test`；BNCI004 为 `01T/02T/03T/04E/05E`。
- **时窗长度全部通过：**BNCI001 为 22 导、1001 样本；BNCI004 为 3 导、1126 样本。标签、分块、有限性检查均通过，日志末尾为 `MISMATCHES 0`，`.err` 未见 traceback。
- 以上是**现有读取日志的核验**；本轮没有重载真实数据。形状检查证明窗口长度，不能单独证明窗口起点；BNCI004 另有逐提示样本核对及切片代码支持。

**建议（不阻断）**

1. 将 N-seg 的“时间结构可利用度的偏宽松上限”改为“特定半块伪标签下的时间位置可预测性诊断”。当前没有证明其构成数学上界；BNCI 的半块也不统一是 10 试次。该问题不改变检验结果，但结果解读须明确限制。
2. 加固对照完整性检查。合成反例显示，非二进制 N-seg 配置和错误的对照折数仍会被接受。生成代码目前正确，且对照不进入确认性判定，因此不列为本轮阻断；建议检查配置元素、实际组合集合和对照折数。
3. 可在冻结后作为结果局限明确报告：M 只匹配折大小及类别人数；N-seg 不量化 Δ 的机制贡献；连续双向滤波及末块状态混杂限制 F 的前向解释。三个独立 Holm 家族也不等于对全部检验联合控制一次错误率。

**实际运行的命令与原样输出摘要**

阅读使用了 `rg`、`nl -ba`、`cat`、`sed`、`tail`、`wc`。所有 Python 均在指定目录先 `. ./env.sh`，再以 `timeout 600 "$PY"` 运行。

- `stats.py --prerun dev_results`：退出码 1；在写标记文件之前失败：
  ```text
  Incomplete: missing lee_s3.json
  ```
- `tests_cv.py --mutations`、`tests_stats.py --mutations`：直接运行分别受只读环境的 Matplotlib 缓存、临时目录写入限制而中止。
- 随后以**内存包装**重跑：CV 仅替换未使用的绘图模块；统计测试仅将临时文件存储替换为内存，未替换估计器或验证逻辑。两套均退出码 0：
  ```text
  MUTANT block_folds: CAUGHT (4 failing checks)
  MUTANT shuffled_folds: CAUGHT (6 failing checks)
  MUTANT nseg_labels: CAUGHT (10 failing checks)
  MUTANT matched_folds: CAUGHT (2 failing checks)
  MUTANT nseg_configs: CAUGHT (2 failing checks)
  ALL PASS
  ```
  ```text
  MUTANT finite: CAUGHT
  MUTANT holm: CAUGHT
  MUTANT check_result(no-op): CAUGHT
  ALL PASS
  ```
- 内联合成反例调用 `check_result`：
  ```text
  nonfinite final fold: REJECTED
  aggregate inconsistent: REJECTED
  wrong test fold size: REJECTED
  nonbinary nseg config: ACCEPTED
  wrong control fold count: ACCEPTED
  ```
- 另验证零方差、样本不足、非有限输入均向两条流程传播 invalid；三个 Holm 家族与独立接口参照均一致。
- 只读解析读取日志得到：
  ```text
  bnci1 subjects= [1, 2, 3, 4, 5, 6, 7, 8, 9] sessions= 18 names_all= True checks_all= True shapes= [(22, 1001)]
  bnci4 subjects= [1, 2, 3, 4, 5, 6, 7, 8, 9] sessions= 45 names_all= True checks_all= True shapes= [(3, 1126)]
  offsets_by_subject= {1: [0], 2: [0], 3: [0], 4: [0], 5: [0], 6: [0], 7: [0], 8: [0], 9: [0]}
  loader_err_traceback= False
  ```
64,159
**结论：PASS-WITH-FIXES。当前还不能冻结。**

核心 CV 实现和确认性判定已通过本轮复核；冻结前仍须完成四人开发预跑，并补齐登记要求的 BA 分解输出。未读取开发集 AUC/BA 数值，未访问禁用数据，未修改文件或看板。

**上一轮四条阻断的核对**

| 上轮阻断 | 本轮结果 |
|---|---|
| 1．BNCI004 错把首段一律当 EOG | **已解决。** [audit.py:107](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/audit.py:107) 按含提示的 32766 段恢复 run，保留首段正式试次；现有全被试读取日志通过。 |
| 2．完整性检查只信汇总字段 | **已解决。** [stats.py:76](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:76) 核对逐折指标、测试索引划分、人数、类别计数、分块顺序及汇总均值。三个原反例重测均被拒绝。 |
| 3．预跑缺人仍成功、标记不全 | **代码已解决，验收未完成。** 当前验证器要求四人齐全、当前代码哈希，并按流程×臂统计工程标记；实际运行因缺被试 3 失败。 |
| 4．负对照解释超出识别能力 | **主要问题已解决。** 已删除对 Δ 的定量归因和二元通过判定；N-perm 的解释也已收紧。“偏宽松上限”仍建议进一步改措辞，见下。 |

**阻断：必须冻结前完成**

1. **四人开发预跑尚未完成，现有标记文件不能作为验收证据。**

   位置：[stats.py:325](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:325)、[logs/prerun_flags.json:1](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/logs/prerun_flags.json:1)、[logs/dev_lee.log:10](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/logs/dev_lee.log:10)。

   当前 `--prerun` 实际报：
   ```text
   Incomplete: missing lee_s3.json
   ```
   现有 `prerun_flags.json` 虽列出 1–4，却仍是旧版汇总字段，没有当前代码输出的 `audit_sha256` 和流程×臂标记；`dev_lee.log` 只见被试 1、2 完成。因此不能据它声称本轮四人验收通过。

   **建议改法：**补齐当前版本产生的四人全臂结果，重新运行当前 `--prerun`，保存成功退出的原样输出及新版标记文件。无需查看分数。

2. **登记要求 BA 的两项分解，实现漏掉 R−M。**

   位置：[PREREGISTRATION.md:72](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/PREREGISTRATION.md:72)、[stats.py:181](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:181)。

   登记要求 R−M、M−K“及其 BA 口径”；代码计算了 `Rba`、`Mba`，但只返回 `d_time_ba`，没有 `d_strat_ba`。实际合成调用确认：
   ```text
   d_strat_ba present: False
   ```

   **建议改法：**返回 `d_strat_ba=Rba-Mba`；补一个检查，验证 AUC、BA 两种口径均满足两项分解之和等于总差。现有 `describe` 会自动汇总新增字段。

**新增设计与判定核对**

- **M 匹配打乱臂实现正确。** `matched_folds` 分别随机排列两类试次池，按各原始块的类别人数依次分配，得到覆盖全会话、互不重叠、逐折大小和类别人数匹配 K 的划分；训练集使用测试集补集，因此训练人数与类别人数也匹配。等长及不等长合成检查均通过。
- **AUC 分解及聚合顺序正确。** 每个种子先平均各折，再平均种子；会话内计算 R−M、M−K，随后平均会话和被试。分解是代数恒等式。M−K 应解释为“固定折大小和类别人数时，随机划分与连续分块的估计差”，不能进一步认定为相邻试次泄漏的净贡献。有限种子也带来随机化误差。
- **N-seg 枚举实现正确。** [audit.py:154](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/audit.py:154) 固定块 0，枚举其余方向的二进制编码；空间超过上限时无放回抽取。组合随机源包含数据集、被试和会话，两条流程共用组合。现有数据块长均为偶数，半块划分没有余数问题。
- **结局表与 `confirm` 一致。** [stats.py:214](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:214) 按 A、B+、C、B−、E、D、F 顺序判定；B− 优先于 E。任一流程检验无效，两条流程均为 invalid。H、TOST、SUP 分别组成两个流程的 Holm 家族；TOST 先取两个单侧 p 的较大者。BCa 不参与分类。独立调用 SciPy 检验接口核对三个家族，结果一致。

**读取核对结果**

指定的六类日志均存在，没有“未见”的文件。

- **BNCI2014_004：**9 名被试、45 个会话，`cue_samples − inventory.samples` 全部为 **0 个样本**，全被试、全会话一致。盘点脚本 [a3_structure.py:73](<PROJECT_ROOT>/m10-candidates/a3_structure.py:73) 已把原始 POS 减一，因此相对于未转换的 GDF POS，加载器采用的是 **POS−1**；这与日志偏移为零并不矛盾。
- **会话名全部通过：**BNCI001 为 `0train/1test`；BNCI004 为 `01T/02T/03T/04E/05E`。
- **时窗长度全部通过：**BNCI001 为 22 导、1001 样本；BNCI004 为 3 导、1126 样本。标签、分块、有限性检查均通过，日志末尾为 `MISMATCHES 0`，`.err` 未见 traceback。
- 以上是**现有读取日志的核验**；本轮没有重载真实数据。形状检查证明窗口长度，不能单独证明窗口起点；BNCI004 另有逐提示样本核对及切片代码支持。

**建议（不阻断）**

1. 将 N-seg 的“时间结构可利用度的偏宽松上限”改为“特定半块伪标签下的时间位置可预测性诊断”。当前没有证明其构成数学上界；BNCI 的半块也不统一是 10 试次。该问题不改变检验结果，但结果解读须明确限制。
2. 加固对照完整性检查。合成反例显示，非二进制 N-seg 配置和错误的对照折数仍会被接受。生成代码目前正确，且对照不进入确认性判定，因此不列为本轮阻断；建议检查配置元素、实际组合集合和对照折数。
3. 可在冻结后作为结果局限明确报告：M 只匹配折大小及类别人数；N-seg 不量化 Δ 的机制贡献；连续双向滤波及末块状态混杂限制 F 的前向解释。三个独立 Holm 家族也不等于对全部检验联合控制一次错误率。

**实际运行的命令与原样输出摘要**

阅读使用了 `rg`、`nl -ba`、`cat`、`sed`、`tail`、`wc`。所有 Python 均在指定目录先 `. ./env.sh`，再以 `timeout 600 "$PY"` 运行。

- `stats.py --prerun dev_results`：退出码 1；在写标记文件之前失败：
  ```text
  Incomplete: missing lee_s3.json
  ```
- `tests_cv.py --mutations`、`tests_stats.py --mutations`：直接运行分别受只读环境的 Matplotlib 缓存、临时目录写入限制而中止。
- 随后以**内存包装**重跑：CV 仅替换未使用的绘图模块；统计测试仅将临时文件存储替换为内存，未替换估计器或验证逻辑。两套均退出码 0：
  ```text
  MUTANT block_folds: CAUGHT (4 failing checks)
  MUTANT shuffled_folds: CAUGHT (6 failing checks)
  MUTANT nseg_labels: CAUGHT (10 failing checks)
  MUTANT matched_folds: CAUGHT (2 failing checks)
  MUTANT nseg_configs: CAUGHT (2 failing checks)
  ALL PASS
  ```
  ```text
  MUTANT finite: CAUGHT
  MUTANT holm: CAUGHT
  MUTANT check_result(no-op): CAUGHT
  ALL PASS
  ```
- 内联合成反例调用 `check_result`：
  ```text
  nonfinite final fold: REJECTED
  aggregate inconsistent: REJECTED
  wrong test fold size: REJECTED
  nonbinary nseg config: ACCEPTED
  wrong control fold count: ACCEPTED
  ```
- 另验证零方差、样本不足、非有限输入均向两条流程传播 invalid；三个 Holm 家族与独立接口参照均一致。
- 只读解析读取日志得到：
  ```text
  bnci1 subjects= [1, 2, 3, 4, 5, 6, 7, 8, 9] sessions= 18 names_all= True checks_all= True shapes= [(22, 1001)]
  bnci4 subjects= [1, 2, 3, 4, 5, 6, 7, 8, 9] sessions= 45 names_all= True checks_all= True shapes= [(3, 1126)]
  offsets_by_subject= {1: [0], 2: [0], 3: [0], 4: [0], 5: [0], 6: [0], 7: [0], 8: [0], 9: [0]}
  loader_err_traceback= False
  ```
