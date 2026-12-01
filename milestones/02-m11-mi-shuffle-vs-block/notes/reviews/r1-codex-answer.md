codex
**结论：FAIL。当前不能冻结。** 已发现会阻止 BNCI004 完成的读取错误，以及能放行损坏结果和不完整开发预跑的检查漏洞。设计可以回答“两种 CV 估计方法相差多少”，但负对照和前向口径的解释需要收紧。

本次只读审查，未修改文件；未读取开发集分数，以下也不报告任何分数。文件链接均指向所审目录。

**阻断（必须冻结前改）**

1. **错误假定每个 GDF 首段都是 EOG，BNCI004 已实际失败。**  
   位置：[audit.py:106](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/audit.py:106)、[PREREGISTRATION.md:28](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/PREREGISTRATION.md:28)。  
   `run_raw < 1` 一律报错，但独立盘点显示 `B0102T.gdf` 首段包含正式试次；盘点还显示 `B0504E.gdf` 存在同类情形。现有 `logs/loader_check.err:327` 原样报：
   ```text
   ValueError: B0102T.gdf: cue inside the first (EOG) segment
   ```
   **建议：**按各 32766 段是否含正式提示恢复 run，允许正式试次位于首段；不得为绕过检查删除这些试次。同步纠正登记里的普遍性断言，重跑两套 BNCI 全被试读取核对，必须正常结束并输出 `MISMATCHES 0`。

2. **完整性检查相信汇总字段，未验证真正用于分析的逐折记录。**  
   位置：[stats.py:95](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:95)、[stats.py:128](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:128)。  
   我用合成结果分别注入以下错误，均被 `check_result` 接受：
   ```text
   nonfinite final fold: ACCEPTED
   aggregate inconsistent: ACCEPTED
   wrong test fold size: ACCEPTED
   ```
   因而末折非有限值能进入前向描述性统计，错误汇总值也能进入确认性分析。`finite_scores=True` 无法替代逐折指标检查。  
   **建议：**校验逐折指标有限且合法、测试人数与类别数、折数及相应块大小；从有效折重算汇总并比对，或直接使用重算值分析。保存测试索引后，还应检查各折完整覆盖、互不重叠及末折身份。把上述反例加入回归测试。

3. **开发预跑缺人仍成功，且工程标记覆盖不全。**  
   位置：[stats.py:254](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:254)、[stats.py:202](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:202)。  
   `--prerun` 通过 `if ...exists()` 静默忽略缺失文件。本次实际只找到被试 1、2，仍以退出码 0 完成；未见要求的 `logs/prerun_flags.json`。此外，当前标记不统计负对照的不收敛和单类预测，也不检查主臂逐折指标的非有限值。  
   **建议：**开发被试 1–4 必须全部存在，缺任何文件都失败；分流程、分臂输出工程标记，覆盖主臂和负对照。预跑同时核对当前代码哈希，完成后保存原样输出。不能把当前两人的输出当作全开发集验收。

4. **负对照的机制解释超出了其识别能力。**  
   位置：[PREREGISTRATION.md:40](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/PREREGISTRATION.md:40)、[PREREGISTRATION.md:41](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/PREREGISTRATION.md:41)。  
   N-seg 检查的是这套伪标签下的时间位置可预测性，不能定量分离“相邻试次相似”的贡献。真实类别的时间排列、块内前后半类别失衡和其他随时间变化的信号都可能贡献可预测性。随机半块方向并不保证每次实现与想象内容无关。  
   N-perm 偏离机会水平应触发排查，不能单凭偏离就断言泄漏或评分缺陷；接近机会水平同样不能排除所有泄漏。当前也没有定义“明显偏离”的阈值。  
   **建议：**冻结前把 N-seg 改述为“特定伪标签下的时间结构可预测性诊断”，删除定量归因；将 N-perm 定为诊断性证据。若要使用“异常/通过”的判断，事先写定聚合口径及判据，否则只描述，不作二元裁决。

**建议（不阻断）**

- **比较设计基本成立，但差异包含分层的影响。**  
  R 与 K 使用相同 k；独立盘点中的会话没有块大小不等问题，因此当前数据的训练样本量对齐。R 同时做分层，K 保留自然类别组成，所以 Δ 同时包含时间分离、训练类别组成和测试折估计精度的差异。Lee 块内类别不平衡不会使两类齐全的 AUC 自动无效，但会影响其方差；训练不平衡也可能改变拟合。登记第 14 行的解读边界应明确包含这些因素。

- **未发现全会话拟合 CSP 或切空间参考点的泄漏。**  
  [audit.py:171](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/audit.py:171) 每折新建流程并只拟合训练数据；本地 pyriemann 的 `tsupdate` 默认关闭。OAS 协方差按试次计算、无标签，跨臂共用合理。MOABB 本地源码确认使用连续数据 IIR 滤波，Lee 默认仅训练阶段。

- **“末块前向”只在训练标签和试次划分上前向。**  
  [audit.py:90](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/audit.py:90) 的整文件滤波以及 MOABB 连续滤波使用边界两侧信号。两臂共享该处理，但 F 不能解释成严格在线、因果预处理的部署评估。协方差只用试次内的**已滤波样本**，不代表原始信号依赖严格局限于试次。

- **GDF 其余关键步骤与登记一致，但尚缺完整实证验收。**  
  E 会话按时间排序的 783 绑定标签；本地 MNE 源码确实将 POS 减一再换算 onset；切片包含结束端点。现有读取核对只验证标签和块，不能发现整体错一个采样点或窗口长度错误，建议补事件样本、时窗形状及边界测试。`loader_check.py:18` 还应显式检查会话总数，避免少返回会话时漏检。

- **Holm、TOST、BCa 的核心计算未见公式错误。**  
  TOST 两个单侧方向正确，取较大 p 后再对两条流程做 Holm；BCa 使用被试级均值重采样。未校正的 90% t 区间不能直接代替 Holm 后等效判定。建议补独立数值参照测试，而不只检查结局字母。

- **结局分类代码有唯一出口，表格应进一步明确。**  
  [stats.py:175](<PROJECT_ROOT>/m11-a3-shuffle-vs-block/stats.py:175) 的优先顺序保证一次只输出一个结局，F 兜底；普通合成情形与表格一致。建议登记明确 A 优先于 B，以及一条流程无效时两条流程均标 invalid 的家族处理方式。A 使用未作家族校正的 BCa 界限，不能宣传为“两流程同时控制错误率的超界证明”。等效界是可接受的事前判断，但“不改变流程排序”并非它能保证的结论。

- **正式分析没有把缺文件当作排除。**  
  `load_all` 对确认性缺文件硬停；BNCI 任一不完整则整套不汇总，符合登记。身份、代码哈希、登记参数、会话数量、标签序列、分块及重复编号已有检查。建议再核验会话名称、数据形状和软件版本；冻结清单也纳入 `tests_stats.py`、`loader_check.py`、`env.sh`。

- **变异检验有效，但覆盖范围有限。**  
  现有变异确实触发针对性失败；它们尚不能证明能发现全会话拟合参考点、错误打分聚合、N-perm 实现错误和窗口错位。合成漂移门槛适合作为固定种子的功能冒烟测试，不能证明对真实漂移的一般灵敏度，也不能校准 N-seg 的机制解释。

**实际运行的命令与原样输出摘要**

所有 Python 均先执行：
```bash
cd <PROJECT_ROOT>/m11-a3-shuffle-vs-block
. ./env.sh
```
并使用 `PYTHONDONTWRITEBYTECODE=1 timeout 300 "$PY"`。

- 用 `nl -ba`、`cat`、`rg` 阅读指定源码、登记、立项页、测试日志和按需定位的盘点记录；核对了本地 MOABB、MNE、pyriemann 相关源码。未重新运行真实数据加载器。
- `"$PY" stats.py --prerun dev_results`：退出码 0，原样关键输出：
  ```text
  "dev_subjects": [
   1,
   2
  ]
  ```
  已有被试的所列异常标记均为零；这不构成四人预跑完成。
- `"$PY" tests_cv.py --mutations`：直接运行因 Matplotlib 试图建立缓存而中止：
  ```text
  OSError: Matplotlib requires access to a writable cache directory
  ```
  随后通过内存包装运行原测试，仅替换未使用的绘图库导入，避免缓存写入；估计器和测试逻辑未替换。原样结尾：
  ```text
  MUTANT block_folds: CAUGHT (4 failing checks)
  MUTANT shuffled_folds: CAUGHT (6 failing checks)
  MUTANT nseg_labels: CAUGHT (10 failing checks)
  ALL PASS
  ```
- 通过内存包装运行 `tests_stats.py --mutations`，仅将临时测试文件操作替换为内存存储。原样关键输出：
  ```text
  MUTANT finite: CAUGHT
  MUTANT holm: CAUGHT
  MUTANT check_result(no-op): CAUGHT
  ALL PASS
  ```
- 用内联合成反例调用 `check_result`：阻断第 2 条的三种损坏均被接受；错误会话名称、异常负对照折数也被接受。
- 未见 `FROZEN.json`；未见 `logs/prerun_flags.json`。现有读取日志未成功完成 BNCI004。
- 按项目要求执行 `board get projects autoresearch`，因 DNS 失败无法读取；未写看板或回执。
tokens used
62,203
