# M13 正式结果与独立复现逐被试对数

交付：2026-11-09 01:22（UTC+8）；模型：GPT-6（Codex）。

比较器已完成，12 项合成测试通过；总返回一致的变异实现被测试抓住。当前同目录 `compare.json` / `compare.md` **仅为合成 JSON 演示，不是科研结果**。没有运行 EEG、没有读取正式结果目录，没有提交 git。正式结果数值一致性：未验证；科研结论：未查到（本任务不做推断）。可交 Docker Claude 审阅后提交。

## 依据和边界

可查依据均为仓库内冻结材料与代码，没有引用外部科研事实，无需 DOI：

- [冻结登记](../../m13-p300-split/PREREGISTRATION.md)，SHA-256 `ed0ed0aec0be3f5bfd1e936ab4806ae442b1ba085ef6096d338595e5771df542`。
- [正式 audit.py](../../m13-p300-split/audit.py)：`process`、`run_arms`、`pipelines`；[正式 aggregate.py](../../m13-p300-split/aggregate.py)：`aggregate` 内的 subject / gate_subjects 还原逻辑。
- [复现说明与歧义表](../m13-codex/README.md)、[rep_audit.py](../m13-codex/rep_audit.py)：`prepare_session`、`session_analysis`、`execute`；[复现封存清单](../m13-codex/MANIFEST.json)。
- [哈希核验记录](verification.json)、[正常测试](tests.log)、[变异测试](mutant.log)。五个复现文件均与 MANIFEST 相符。比较器不导入两套实现或 EEG/数值库，仅使用 Python 标准库。

开发期间只向本目录新建文件。仓库先前已有其他改动，未处理。没有改冻结登记、正式实现或复现实现，没有进行 git add/commit。

## 输入及运行

工作目录为仓库根。只按精确文件名读取，不递归扫描，不读取 aggregate、smoke 或开发集文件。正式输入：`FORMAL/<dataset>/<subject>-main.json` 和 `<subject>-null.json`；复现约定：`INDEPENDENT/<dataset>/<subject>.json`，一个文件包含真实和负对照结果。由后续执行方把复现任务输出到这一命名布局，无需改冻结实现。开发被试 1 不接收。

默认核对六数据集全部确认集：008 被试 2..8，009 2..10，BI2013a 2..24，003 2..10，Huebner 2..13，Lee 2..54，共 113 人。名单来源为正式 aggregate.py 的 SUBJECT_LISTS。每人三文件任一缺失均报；两侧同时缺失也报，不以两侧文件交集充当完整样本。`--datasets` 显式缩小到某些数据集时，仍要求选中数据集的全部确认集。未选择的数据集、非约定文件名不扫描，不据部分范围声称完成全登记。

以下命令供**正式结果获准对数后**运行，本次未执行：

```bash
export PYTHONPATH=<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
python3.12 replications/m13-compare/compare.py   /path/to/formal /path/to/independent   --output replications/m13-compare/output
# 两档默认同时输出；也可显式改阈值，或显式限定数据集：
python3.12 replications/m13-compare/compare.py   /path/to/formal /path/to/independent   --datasets BNCI2014_009 --thresholds 0.000001 0.01   --output replications/m13-compare/output-009
```

输出路径必须位于本目录。输出 `compare.json` 与 `compare.md`；JSON 包含输入路径和 SHA-256、结构明细、被试值、绝对差、全体和逐数据集的中位数/最大值/最大值全部并列被试/逐阈值超标清单。Markdown 按结构→数值顺序展示，同样列出超标被试。坏 JSON 报 input_errors；缺文件、字段、身份/版本/种子错误、非有限值、坏分数标记都报错，不当作数值一致。缺字段不等同于有解释的 null。

退出码：0=`consistent`；1=`review_expected_differences`（有已声明候选解释的差异，需要人工审查）；2=`unexpected_discrepancies`（结构/输入/缺失/内部汇总不一致）。1 和 2 均不能当放行。已声明差异不会从分布或超标清单中消失。

数值阈值为严格 `abs(formal-independent) > threshold`。默认 1e-6 与 0.01；1e-6 是容差一致，严格意义的逐位相等需 `--thresholds 0 0.01`。结构数值容差固定 1e-9，排除集合/会话身份精确比对。主/负对照结构分别对照，也检查正式 main/null 的结构。会话命名按原字符串精确对齐，不猜测别名。

## 字段映射表

记 `S` 为会话，`P` 为 P1/P2，`A` 为臂，`r` 为 0..4。正式 sessions 是按会话名索引的对象；复现 sessions 是列表，按 `session` 字段转为对象，拒绝重名。两套字符/试次在此均指目标选择试次，闪烁数单列。

| 正式字段 / 计算 | 复现字段 / 计算 | 核对口径 |
|---|---|---|
| dataset / subject | dataset / subject | 文件名、内容身份一致 |
| engineering=false，null=false/true | schema=m13-independent-v1，mode=confirmation | 模式严格校验 |
| seeds=[0..4] | cv_seeds=[0..4] | 拒绝冒烟种子集 |
| versions.sklearn | versions.scikit-learn | 其余 mne/moabb/pyriemann 同名；核对登记版本 |
| 冻结登记/实现身份 | prereg_sha256 / implementation_sha256 | 复现必须等于已封存的登记和 rep_audit hash |
| sessions[S] | sessions[i].session=S | 会话集合，不按列表位置配对 |
| sessions[S].excluded 是否存在 | sessions[i].status=excluded | 比对状态，不要求原因文本逐字相同 |
| sessions[S].excluded_runs | run_checks 中 status=excluded 的 run | 排序后比较集合 |
| sessions[S].runs[run] | run_checks[i]，run 为键 | 完整 run 名集合和诊断 |
| runs[run].n_chars | run_checks[i].n_trials | 包括被排除 run 的诊断数量 |
| runs[run].boundary_thr_s | run_checks[i].threshold_s | 边界阈值 |
| runs[run].min_boundary_gap_s | run_checks[i].min_boundary_s | 允许无边界时 null |
| runs[run].boundary_gap_ge_win | run_checks[i].gap_ge_win | 布尔/无边界 null |
| sessions[S].n_chars | 未排除 run 的 n_trials 之和 | 会话保留试次数 |
| sessions[S].n | 未排除 run 的 n_epochs 之和 | 会话保留闪烁数；正式 excluded 会话不写 n，按 n_chars×登记 N 派生并明确属派生 |
| sfreq / win_s（顶层） | sessions[i].sfreq / window_s | 每会话比对采样率与实际窗口长度 |
| sessions[S][P/A].train_size_mean | analysis.results[P].mean_n_train[A] | 两侧都只有可对齐的跨折、跨种子均值 |
| sessions[S].nullr[P/A].train_size_mean 的五抽均值 | null.repetitions_detail[P][r][A].mean_n_train 的均值 | 负对照训练均值 |
| sessions[S][P/A].auc → 会话等权均值 | subject_results[P].auc[A]，并由 analysis.results[P].auc[A] 重算 | R/C/RG/Rm；009 加 R3/C3 |
| 每会话 auc(R)−auc(C)，再均值 | subject_results[P].delta.R_minus_C | 主 Δ，会话内配对 |
| 每会话 auc_within_char(R)−auc_within_char(C)，再有效会话均值 | subject_results[P].delta.within_R_minus_C；会话 within_auc | 字符内 Δ |
| 每会话 auc(Rm)−auc(RG)，再有效会话均值 | subject_results[P].delta.Rm_minus_RG | 配对，不减不匹配会话均值 |
| 每会话 auc(R3)−auc(C3)，再均值 | subject_results[P].delta.R3_minus_C3 | 仅 009 |
| nullr[P/R或C].auc → 五抽均值 → 会话均值 | null.subject_results[P].R/C；会话 null.results[P].R/C | 负对照两臂 |
| nullr 的 R−C → 五抽均值 → 会话均值 | null.subject_results[P].delta；会话 null.results[P].delta | 负对照 Δ |
| 无独立被试汇总字段 | subject_results 与 null.subject_results | 每个被比较的存储汇总还须与其会话重算值相符（1e-12）；会话存储 Δ 也核对两臂差 |
| 无逐折 n_train | analysis.seeds[P][seed][A].folds[].n_train | 明确报 not_recorded；不能拿正式均值冒充逐折一致 |

主 R/C 等必需臂不允许 null；RG/Rm 因训练不足可为 null，正式须有跳过折计数，复现须有 train_class_lt_10 折记录。有效会话均值遵循各臂可用集合；次分析严格会话内配对再平均。两侧均无有效值保留 null，单侧有值报 availability 意外不一致，不填 0、不填 0.5。所有会话均排除时保留结构与 null 指标，不伪造数值分布。

## 已声明的候选差异与报告分类

依据上链复现 README 的「登记歧义与本实现选择」表，并读代码确认：

| 候选来源 | 比较器处理 |
|---|---|
| P2：正式整数抽点；复现 resample_poly 抗混叠 | P2 数值差异列 expected_possible；原始 sfreq/window 差异仍是 unexpected |
| P1：正式 LR max_iter=1000；复现库默认 | P1 数值差异列 expected_possible；不能仅凭该候选解释免责，需检查实际收敛情况 |
| C/C3：随机序列/尾块分配；Rm：保留抽样和 RNG 消耗次序 | 受影响数值附候选原因；C/C3/Rm 训练均值差列 expected_possible；R/RG 训练均值差仍 unexpected |
| 字符内：正式所有种子格池化；复现每种子格均值后种子等权 | 字符内 Δ 差附 within 原因 |
| null：正式 default_rng([subject,session,draw])；复现连续 RandomState 和独立种子公式；重抽 100 vs 10000 | 负对照值和平均训练量差列 expected_possible |
| epoch 恢复、ISI 中位数、n_times/sfreq 窗口、RG/Rm 坏折整会话无值、固定无标签变换、伏特→微伏、Lee 逐会话加载 | 两侧当前采用相容口径；结构/可用性偏差报 unexpected，并留给审阅者诊断，不自动放过结构错配 |
| 无数字 run 排序 | 两侧排序约定不同；实际登记 run 有数字（复现说明的声明）；若影响排除/结构会报 unexpected，不自动重映射 |
| bootstrap 序列、单数据集区间、小样本处理、负对照异常时是否暂缓主结果 | 本工具逐被试，不比较汇总区间或科研判定；两种聚合器的这些差别不在本任务范围 |

因此，**当前两条管线的所有数值差异都有至少一个已声明的候选解释**，被列在“预期可能不一致”；报告状态仍非一致，并完整保留 >1e-6 / >0.01 的值和被试，审阅者必须继续定位。结构、缺失、非有限、内部映射/汇总错配始终独立报 unexpected。不能从一个候选原因推导某次差异已被解释。

P1/P2 对调测试使用原本相差 0.1 的哨兵值，完整对调产生两管线明显差异；仅汇总对调被内部核对捕获。若两管线所有输入值恰好相等，单凭这些 JSON 无法辨认其标签被同时对调；不能声称此工具证明了原始 EEG 与管线标签的来源正确。

## 合成测试命令与原样输出

所有临时 JSON 位于本目录的自动清理子目录；不读取真实输入。测试 subprocess 只启动比较 CLI，不启动 audit。正常与变异运行采用相同环境：

```bash
export PYTHONPATH=<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3.12 replications/m13-compare/tests_compare.py
python3.12 replications/m13-compare/tests_compare.py --mutant
```

变异模式通过 unittest.mock 真正把被测 compare_records 替换为固定空清单、status=consistent 的函数，不改磁盘源文件。该进程中同一测试套件的反例断言必须失败。CLI 子进程不继承 mock，所以其单项仍通过；整体退出 1 即抓住变异。

正常实现，退出码 0：

```text
test_arm_difference_point02 (__main__.CompareTests.test_arm_difference_point02) ... ok
test_cli_synthetic (__main__.CompareTests.test_cli_synthetic) ... ok
test_equal (__main__.CompareTests.test_equal) ... ok
test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) ... ok
test_missing_null (__main__.CompareTests.test_missing_null) ... ok
test_missing_subject_and_both_absent (__main__.CompareTests.test_missing_subject_and_both_absent) ... ok
test_pipeline_mapping_swap (__main__.CompareTests.test_pipeline_mapping_swap) ... ok
test_run_exclusions (__main__.CompareTests.test_run_exclusions) ... ok
test_secondary_unavailable (__main__.CompareTests.test_secondary_unavailable) ... ok
test_session_exclusions (__main__.CompareTests.test_session_exclusions) ... ok
test_summary_mapping_swap (__main__.CompareTests.test_summary_mapping_swap) ... ok
test_training_and_window (__main__.CompareTests.test_training_and_window) ... ok

----------------------------------------------------------------------
Ran 12 tests in 0.051s

OK
```

总返回一致的变异，退出码 1：

```text
test_arm_difference_point02 (__main__.CompareTests.test_arm_difference_point02) ... ERROR
test_cli_synthetic (__main__.CompareTests.test_cli_synthetic) ... ok
test_equal (__main__.CompareTests.test_equal) ... ERROR
test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) ... 
  test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value='<MISSING>') ... FAIL
  test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value=None) ... FAIL
  test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value=nan) ... FAIL
  test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value=inf) ... FAIL
  test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value='0.7') ... FAIL
test_missing_null (__main__.CompareTests.test_missing_null) ... ERROR
test_missing_subject_and_both_absent (__main__.CompareTests.test_missing_subject_and_both_absent) ... ERROR
test_pipeline_mapping_swap (__main__.CompareTests.test_pipeline_mapping_swap) ... ERROR
test_run_exclusions (__main__.CompareTests.test_run_exclusions) ... FAIL
test_secondary_unavailable (__main__.CompareTests.test_secondary_unavailable) ... ok
test_session_exclusions (__main__.CompareTests.test_session_exclusions) ... FAIL
test_summary_mapping_swap (__main__.CompareTests.test_summary_mapping_swap) ... FAIL
test_training_and_window (__main__.CompareTests.test_training_and_window) ... FAIL

======================================================================
ERROR: test_arm_difference_point02 (__main__.CompareTests.test_arm_difference_point02)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 92, in test_arm_difference_point02
    d = out['distributions']['P1/main/auc/RG']['all']
        ~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^
KeyError: 'P1/main/auc/RG'

======================================================================
ERROR: test_equal (__main__.CompareTests.test_equal)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 83, in test_equal
    self.assertEqual(out['distributions']['P1/main/auc/R']['all']['max'], 0.)
                     ~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^
KeyError: 'P1/main/auc/R'

======================================================================
ERROR: test_missing_null (__main__.CompareTests.test_missing_null)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 107, in test_missing_null
    self.assertEqual(run(f, r)['missing'][0]['absent'], ['null'])
                     ~~~~~~~~~~~~~~~~~~~~^^^
IndexError: list index out of range

======================================================================
ERROR: test_missing_subject_and_both_absent (__main__.CompareTests.test_missing_subject_and_both_absent)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 100, in test_missing_subject_and_both_absent
    self.assertEqual(run(f, {})['missing'][0]['absent'], ['independent'])
                     ~~~~~~~~~~~~~~~~~~~~~^^^
IndexError: list index out of range

======================================================================
ERROR: test_pipeline_mapping_swap (__main__.CompareTests.test_pipeline_mapping_swap)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 139, in test_pipeline_mapping_swap
    self.assertAlmostEqual(out['distributions']['P1/main/auc/R']['all']['max'], .1)
                           ~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^
KeyError: 'P1/main/auc/R'

======================================================================
FAIL: test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value='<MISSING>')
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 130, in test_missing_nonfinite_and_null
    self.assertTrue(run(f, r)['unexpected'])
AssertionError: [] is not true

======================================================================
FAIL: test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value=None)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 130, in test_missing_nonfinite_and_null
    self.assertTrue(run(f, r)['unexpected'])
AssertionError: [] is not true

======================================================================
FAIL: test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value=nan)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 130, in test_missing_nonfinite_and_null
    self.assertTrue(run(f, r)['unexpected'])
AssertionError: [] is not true

======================================================================
FAIL: test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value=inf)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 130, in test_missing_nonfinite_and_null
    self.assertTrue(run(f, r)['unexpected'])
AssertionError: [] is not true

======================================================================
FAIL: test_missing_nonfinite_and_null (__main__.CompareTests.test_missing_nonfinite_and_null) (value='0.7')
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 130, in test_missing_nonfinite_and_null
    self.assertTrue(run(f, r)['unexpected'])
AssertionError: [] is not true

======================================================================
FAIL: test_run_exclusions (__main__.CompareTests.test_run_exclusions)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 119, in test_run_exclusions
    self.assertTrue(any(x['field'].endswith('/excluded_runs') for x in run(f, r)['unexpected']))
AssertionError: False is not true

======================================================================
FAIL: test_session_exclusions (__main__.CompareTests.test_session_exclusions)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 114, in test_session_exclusions
    self.assertTrue(any(x['field'].endswith('/excluded') for x in run(f, r)['unexpected']))
AssertionError: False is not true

======================================================================
FAIL: test_summary_mapping_swap (__main__.CompareTests.test_summary_mapping_swap)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 146, in test_summary_mapping_swap
    self.assertTrue(any('rep_summary' in x['field'] for x in run(f, r)['unexpected']))
AssertionError: False is not true

======================================================================
FAIL: test_training_and_window (__main__.CompareTests.test_training_and_window)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-compare/tests_compare.py", line 153, in test_training_and_window
    self.assertTrue(any('/sfreq' in x['field'] for x in out['unexpected']))
AssertionError: False is not true

----------------------------------------------------------------------
Ran 12 tests in 0.038s

FAILED (failures=9, errors=5)
```
