# M15 独立盲复现：第一阶段

2026-11-10；执行方：Windows Codex，经 WSL 系统 Python 运行。

第一阶段工程实现与合成自测完成。未执行任何真实会话；`out/synthetic/session.json` 只含合成输入结果，不能进入真实数据汇总。第二阶段必须等 Docker Claude 续单，并先读 `PROGRESS.md`；本阶段没有启动第二阶段脚本或后台任务。

## 独立性与边界

- 实现依据为冻结 `m15-load-vs-drift/PREREGISTRATION.md` v1.9、允许读取的名单与文本元数据；未打开、搜索、导入正式实现或既有结果，也未打开其他复现目录的文件内容。
- 登记 SHA-256：`098e163e7a244d5165eaf43a99497ad09e48b9454e7ca889fa203c6907dbe53e`；名单 SHA-256：`6d631faccf069a627f9df658da8b00ccd1ae9b1db4831d5ec9824994dedee928`。核对使用任务允许的 FROZEN.json；没有对禁读源码作哈希读取。
- 元数据清单读取 92 个 events.tsv 及对应 channels.tsv；开发集为 ds003523 四人七会话、ds004117 两人两会话，另有 ds004117 确认集二十一人。清单不是 EEG 结构准入结果；最终准入须在第二阶段截窗越界标记后确定（登记第 2 节，PREREGISTRATION.md:34）。
- 初始一次未加路径范围的 `git status --short` 列出了其他复现目录的文件名；没有打开其内容。随后状态查询全部限定本目录。此范围过宽的目录名展示留给 Docker Claude 审查，不隐去。实现未借用这些目录的内容。
- `checks/verify_phase1.py` 在合成测试及元数据清点期间阻止真实 EEG 打开、禁读实现/结果、联网和目录外写入；`checks/access_audit.json` 中上述尝试均为空。该审计的覆盖范围是该测试进程，不是整个系统的历史访问审计。
- 只在本任务目录新建交付文件；临时构建、导出与测试临时目录在本单指定的 Windows work 目录。未提交 Git，未触碰 Hinss2021 封存组或任何 resources/final。

## 实现与输出约定

`rep_session.py`：事件解析、逐 run 管线、保持窗与 Welch 特征、结构准入、三构造各二十次抽样、两种 CV、置换、诊断与独立事件回读。真实 EEG 入口另加 `--allow-real-eeg`，防止本阶段误调用。

```bash
"$M15_PYTHON" replications/m15-codex/rep_session.py ds004117 sub-010 ses-01 "$DATA_ROOT" "$OUTPUT_JSON" --allow-real-eeg --drop-run 1
```

`DATA_ROOT` 指单个数据集的根目录（其下一层为 sub-*），不是两数据集的共同父目录。所有输出位置由位置参数或环境变量提供；数值库强制单线程、Hugging Face 离线。

| JSON 键 | 含义 |
|---|---|
| schema / status | 输出格式；complete 或 structural_exclusion；读取失败和确定性错误直接失败，不能伪装结构排除 |
| dataset / subject / session / drop_run | 对象身份；敏感性结果与主结果分开保存 |
| trials | 包括占位试次的完整时间序列；index、run、run_index、identity、onset、condition、bad、in_bounds、usable |
| trials[].id | `run-<原号>:trial-<事件身份>`；外层三项对象身份与此 ID 联合唯一 |
| structure | 同一可用标记重算的 k、各段两类计数、总数、段分配、越界数与准入状态 |
| repetitions[r][B/C/T] | 排序后的 indices、trial_ids、labels、segments、balance；按 r 对位 |
| repetitions[r][构造].cv[shuffled/blockpair] | 会话重复内分数、每行的 fold_assignment、各折 train/test 行索引与 ID、折分数、训练折 scaler_mean 和迭代数 |
| aucs[构造][CV] / delta[CV] / D | 依登记逐层等权汇总；差值与两种 CV 的描述性差存此处，不在报告中展示 |
| permutations[构造][CV][j] | 重复零的每次置换标签、折分配和折分数；行索引锚到 repetitions[0] 同构造的 trial_ids |
| permutation_mean | 会话内置换均值 |
| metadata / provenance | 原始事件/通道文本哈希、原采样率、所选通道、实现哈希、依赖版本、UTC 与线程设置 |

结构不合格的会话不拟合模型，JSON 保留完整结构证据，并另写同名 `.exclusions.tsv`；它没有分数或伪造重复。作业错误不写成功 JSON。任何代码变更后须在新输出根统一重跑，不复用旧版本结果（登记第 7 节，PREREGISTRATION.md:125）。

`rep_aggregate.py` 先重算结构、抽样、标签、折分配及各层均值，再做被试和数据集汇总。确认集与开发集按清单分开，敏感性只替换指定对象；输入只认规范对象路径，拒绝混合代码/依赖版本和合成结果。缺会话、整人结构排除、自然人重复身份和完整性门均单列。输出 `subjects`、`descriptive_remaining_sessions`、`estimates`、`permutations`、`balance`、`run_balance`、`stratified`、`session_phases`、`exclusions` 与 `missing`。不合并两个数据集；描述性分层没有区间或判定标签。

精确置换参照宽度不在允许读取的登记中逐格列出，而任务禁读 wcal_results.json。程序接受另外授权提供的 `--reference-widths` JSON，形状为 `{数据集: {B/C/T: {shuffled: 宽度, blockpair: 宽度}}}`。未提供时诊断状态明确为 `not_evaluated_missing_reference_widths`，不以登记中的范围猜逐格宽度，不声称置换诊断通过。该项留待第二阶段派单方提供授权输入或另派独立校准，不阻碍本阶段工程自测。

## 含糊点、两种读法与本实现选择

| 位置 | 两种读法 | 本实现选择与影响 |
|---|---|---|
| 登记第 2 节，:30–33 | 依通用说明按 onset 重排；或遵从后附机器规则保留文件/trial 顺序并查下降 | 用后者；onset 下降即错误，不静默重排 |
| 第 3.1 节，:42 | 只排除窗超出 run 末尾；或也排除窗起点早于 run 开头 | 两端均必须在 run 内；避免 Python 负索引回绕。所读元数据未据此推断任何 EEG 结论 |
| 第 3.2 节与第 7 节，:57、:126 | 试次 ID 是字符串行名；或是可独立回读的事件身份 | ds003523 用从一开始的第几个 Stim Onset，ds004117 用 trial 整数；与原 run 号组成 ID。比对其他实现时应先规范化编码，不能只比较字符串外观 |
| 第 3.3 节，:61 | 先测试前半区；或先训练前半区 | 第一折测试 S1/S2，第二折测试 S3/S4；按半区规范化比较。两折等权均值与顺序无关 |
| 第 3.5 节，:72 | 回读抽查随机流复用构造；或独立派生 | 独立 seed(dataset, subject, session, "reread")；候选为可用试次，最多取三个。回读绕过主解析函数，不核对 EEG 数值 |
| 第 5 节，:104 | 自助区间用通常置信水平；或沿用调整后的水平；percentile/BCa 未指定 | 沿用调整后的置信水平，percentile、NumPy 默认 linear 分位数；一万次被试有放回抽样，seed(dataset, cohort, CV, "bootstrap")。只作描述，不用于判定 |
| 第 3.4 节，:66；开发集定义 :24 | 所有 ds003523 对象都强制三会话；或只有确认集强制三会话 | 确认集固定三会话；开发集按允许元数据中的现有会话清单，防止把开发集缺省会话误报成失败 |
| 第 7 节，:124 | 未返回会话的结构状态未知就删除分母；或保守保留 | 缺结果会话先保留在结构合格会话分母上界，并标 unknown_missing_in_denominator；只有有证据的结构排除才从该分母扣除，避免缺失让完成率变好 |
| 第 2 节敏感性，:35 | 去 run 后沿用原序号/分段；或对保留 run 重建序列和四段 | 重建序号、分段、k 与全部抽样，保留原 run 编号；敏感性文件替换指定主对象，分别汇总，不混用 |
| 第 4.1 校准段，:100；第 3.1，:40、:43；修订说明 :181 | 校准段残留维数；或实际通道数乘频段数 | 特征采用固定通道规则。独立盲复现不重写冻结 synth/wcal（:181 明确不要求）；不读取其结果，宽度诊断待授权输入 |
| 第 3.5 节，:71 | run 比例也先按被试均值；或按拥有该 run 的会话均值 | 用文字明确的后者，同时报会话数；其余平衡量仍按重复、会话、被试逐层等权 |

上述选择没有改变研究判定阈值或替用户作机制解释。若 Docker Claude 判断某项会影响两实现对照，应在看真实分数前记录处理方式；不要凭正式源码改写成“独立”实现。

## 环境与执行修复记录

指定 `<RUNNER_DIR>/venvs/eeg/bin/python` 是失效链接；没有修环境或安装包。使用任务允许的 `/usr/bin/python3.12`，以 PYTHONPATH 加入原 venv 的 site-packages。当前系统 Python 为 3.12.3，冻结环境记为 3.12.15；两者有解释器补丁版本差，真实数据一致性尚未验证。实际依赖为 numpy 2.4.6、scipy 1.17.1、scikit-learn 1.9.1、mne 1.13.2，与冻结的数值依赖一致。

初始多层 PowerShell/WSL 内嵌 Python 引号被剥离，出现 SyntaxError；未运行分析。已改为 PowerShell UTF-8 Base64 传送 bash 文本，后续命令成功。没有因此停止任务。先写测试后执行的首轮为预期的缺实现导入失败；独立实现后转绿。最后另将校验函数置空及判定函数故意改坏，反例测试如预期失败，日志在 `checks/mutation_verification.log`；这不是正常自测失败。

本项目没有可调用的 CodeGraph MCP；本任务不检索既有实现结构、不初始化索引。只用允许的文本和新写的文件。项目约定已读取；任务显式限定的独立实现和写入边界优先于通用工作流。

## 自测命令与原样输出

从仓库根运行，下列临时目录是本单授权目录；移植时改环境变量即可。

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH=<RUNNER_DIR>/venvs/eeg/lib/python3.12/site-packages
export TMPDIR=<RUNS_DIR>/<run-id>/work
export M15_PYTHON=/usr/bin/python3.12
"$M15_PYTHON" replications/m15-codex/rep_aggregate.py --selftest
```

```text
PASS: known positive effect, null effect, missing session, whole-person structural exclusion
PASS: completeness gates, duplicate/foreign subjects, natural-person identity conflicts
PASS: ordered classification boundaries, manual t interval, deterministic subject bootstrap
PASS: aggregate synthetic selftest (summary fixtures; full session validation tested separately)
```

```bash
"$M15_PYTHON" replications/m15-codex/rep_session.py --selftest
```

```text
test_balancing_diagnostics (test_replication.SessionTests.test_balancing_diagnostics) ... ok
test_complete_synthetic_and_corruption (test_replication.SessionTests.test_complete_synthetic_and_corruption) ... ok
test_constant_predictions_fail (test_replication.SessionTests.test_constant_predictions_fail) ... ok
test_convergence_warning_is_error (test_replication.SessionTests.test_convergence_warning_is_error) ... ok
test_cv_k4_and_train_scaler (test_replication.SessionTests.test_cv_k4_and_train_scaler) ... ok
test_k_and_baba (test_replication.SessionTests.test_k_and_baba) ... ok
test_loader_with_synthetic_raw (test_replication.SessionTests.test_loader_with_synthetic_raw) ... ok
test_metadata_channels_and_onset_errors (test_replication.SessionTests.test_metadata_channels_and_onset_errors) ... ok
test_parse_and_independent_reread (test_replication.SessionTests.test_parse_and_independent_reread) ... ok
test_placeholders_and_no_usable (test_replication.SessionTests.test_placeholders_and_no_usable) ... ok
test_seed (test_replication.SessionTests.test_seed) ... ok
test_welch_and_window (test_replication.SessionTests.test_welch_and_window) ... ok

----------------------------------------------------------------------
Ran 12 tests in 2.000s

OK
PASS: synthetic RawArray filter/reference/resample/window/Welch; no dataset EEG opened
PASS: session synthetic selftest
```

会话测试包括：确定性种子与方向切换、最小 k、训练折标准化、常数预测拒绝、收敛警告失败、事件独立回读、特征频段与截窗、坏试次和越界、平衡诊断、完整重复与置换和篡改反例。EEG 读入接口用合成 RawArray 替身验证；测试中的空 .set 是临时合成哨兵，读取器已替换，没有读取任何数据集 EEG。

审计与合成输出的可复跑命令：

```bash
"$M15_PYTHON" replications/m15-codex/checks/verify_phase1.py "$PWD/replications/m15-codex" "$TMPDIR" <DATA_DIR>/openneuro "$PWD/m15-load-vs-drift"
```

本次审计原样输出在 `checks/verification.log`，访问清单在 `checks/access_audit.json`；合成数值只保存在 `out/synthetic/session.json`。没有重跑第 4.1 节的大规模合成验收，也没有把工程自测称作该验收；登记 :181 明确盲复现不要求独立重写冻结合成校准。

## 第二阶段命令：仅准备，未执行

前提：Docker Claude 另派续单、确认 M13 被试 12 补跑完成且本机独占内存解除；先读 PROGRESS.md。先审阅本实现、上述歧义和 Python 补丁版本差。真实读取、系统与大文件内存行为仍待验证。

单个会话的调用格式见前文。批量脚本 `run_stage2.py` 按清单串行执行全部开发会话、ds004117 确认集及两项去 run 敏感性；通过标准结果校验且代码哈希一致的既有结果才复用。系统/读写类错误至多重试两次，确定性错误不盲重试。控制脚本保存 PID、启动时刻、/proc 启动标识、命令和日志到输出根的 stage2_jobs.json，并覆盖 PROGRESS.md。仍在跑的同身份进程不得重复提交。

Windows PowerShell 续单启动示例（本阶段没有执行此行）：

```powershell
wsl -e bash -lc "cd <PROJECT_ROOT> || exit 9; export M15_REPO=<PROJECT_ROOT> M15_DATA_PARENT=<DATA_DIR>/openneuro M15_OUT=<PROJECT_ROOT>/replications/m15-codex/out M15_MANIFEST=<PROJECT_ROOT>/replications/m15-codex/metadata_manifest.json M15_PYTHON=/usr/bin/python3.12 PYTHONPATH=<RUNNER_DIR>/venvs/eeg/lib/python3.12/site-packages TMPDIR=<RUNS_DIR>/<run-id>/work; setsid -f bash <PROJECT_ROOT>/replications/m15-codex/stage2.sh > <PROJECT_ROOT>/replications/m15-codex/out/stage2.log 2>&1 < /dev/null"
```

提交后必须立即在 PROGRESS.md 记录后台控制进程身份及日志路径；数分钟后另开 WSL 调用查 PID、启动时间、命令行和日志更新时间，结合 stage2_jobs.json核对，不能仅凭 PID。精确参照宽度若获授权输入，在同一启动命令中另设 M15_REFERENCE_WIDTHS。任务不允许自行下载真实数据；也不运行 ds003523 确认集。

无后台方式的等价参数形式（同样未执行）：

```bash
"$M15_PYTHON" replications/m15-codex/run_stage2.py --manifest "$M15_MANIFEST" --data-parent "$M15_DATA_PARENT" --output-root "$M15_OUT" --authorize-real-eeg
```

汇总单独复跑形式：

```bash
"$M15_PYTHON" replications/m15-codex/rep_aggregate.py --manifest "$M15_MANIFEST" --dataset ds004117 --cohort confirm --input-dir "$M15_OUT/ds004117" --output "$M15_OUT/ds004117/aggregate_confirm.json"
```

另加 `--drop-run 1` 或 `--drop-run 4` 并指定不同输出文件，可分别替换 sub-010 或 sub-022。两个开发集改用 `--cohort dev_prerun`，目录和 dataset 参数对应改变。缺失或失败不换人、不删分母；结构排除与缺失分开报告。

第二阶段完成后，Docker Claude 才将两套实现逐对象比对，按登记第 10 节核对试次身份、k、折分配和差值；本阶段没有比对真实结果、没有研究结论。

## 第二阶段运行记录

派遣：<run-id>。本节是实际记录，取代上文“仅准备”示例。

状态 DONE：32 个对象均已串行尝试，done 0、excluded 0、failed 32。所有会话在写出 JSON 时确定性报错 TypeError: Object of type bool is not JSON serializable，没有产生真实会话结果。五份汇总文件已生成，但输入会话结果为空，不能用于两实现比对。失败不是结构排除，未取得可交付 k。证据：out/stage2_jobs.json、checks/phaseB_verification.json 及各对象 .log。

范围：ds003523 开发集四人七会话、ds004117 开发集两人、ds004117 确认集二十一人，以及 sub-010 去 run-1、sub-022 去 run-4。未运行 ds003523 确认集。

开始 UTC：2026-11-11T01:16:25.010328+00:00；结束 UTC：2026-11-11T01:20:47.367233+00:00。控制器耗时 262.357 s；子进程最高峰值 922580 KiB。耗时由 monotonic 计时，峰值为 Linux wait4 子进程 ru_maxrss，不是整机内存。每对象一次尝试，无分析重试；系统或读写类重试规则未触发。

解释器：/usr/bin/python3.12，3.12.3 (main, Aug 31 2026, 10:18:26) [GCC 13.3.0]；numpy 2.4.6、scipy 1.17.1、scikit-learn 1.9.1、mne 1.13.2。解释器补丁版本差沿用第一阶段，未安装或修改环境。数值库单线程，HF_HUB_OFFLINE=1、PYTHONDONTWRITEBYTECODE=1；TMPDIR 为 /tmp/m15-stage2-<run-id>。未下载数据。

实际命令（PowerShell）：

    wsl -e bash -lc "cd <PROJECT_ROOT> || exit 9; export M15_REPO=<PROJECT_ROOT> M15_DATA_PARENT=<DATA_DIR>/openneuro M15_OUT=<PROJECT_ROOT>/replications/m15-codex/out M15_MANIFEST=<PROJECT_ROOT>/replications/m15-codex/metadata_manifest.json M15_PYTHON=/usr/bin/python3.12 PYTHONPATH=<RUNNER_DIR>/venvs/eeg/lib/python3.12/site-packages TMPDIR=/tmp/m15-stage2-<run-id>; setsid -f bash <PROJECT_ROOT>/replications/m15-codex/stage2.sh > <PROJECT_ROOT>/replications/m15-codex/out/stage2.log 2>&1 < /dev/null"

提交后立即核对控制 PID 976439、启动 UTC 2026-11-11T01:16:25.010328+00:00、Linux 启动标识 3607905 与命令行；约两分钟后另开 WSL 调用再次核对控制器及当时的会话子进程，并记录日志及账本更新时间。结束后同身份控制器不存在。out/stage2.log 只在聚合与控制器结束时输出；运行中更新证据为会话日志和对象账本。证据：checks/phaseB_process_checks.json、out/stage2_controller.json。

修订与自修记录：
- stage2.sh 增加必需 PYTHONPATH 检查（缺变量时提示 PYTHONPATH required），缺变量反例和 shell 语法检查通过。
- run_stage2.py 仅补工程信息：控制器身份、逐尝试开始/结束、退出码、耗时、峰值内存。wait4 小进程验证通过。完成全部尝试后状态 DONE，失败对象仍为 failed。会话及聚合核心代码哈希与第一阶段相同，没有依据真实结果改分析实现。
- 初次只读查询出现 PowerShell/WSL 引号错误（unexpected EOF），已改用 UTF-8 Base64 传送。报告辅助脚本的宿主模板语法错误也已在执行前自行修正，均未启动分析、未增加会话尝试次数。实际后台提交使用上面的直接 wsl 命令。
- 本单不增加可选的敏感性联合剔除，也不追加置换随机流说明；保留第一阶段实现及现有说明，依据本单“可做可不做”范围执行。
- 未提供参照宽度，诊断为 not_evaluated_missing_reference_widths。未写 Modal 启动层，未读取禁读实现或结果，未比较正式结果，未提交 Git。
- 根目录 stage2_jobs.json 是 out/ 同名账本的交付副本。第一阶段原交接保存在 checks/phase1_progress.md。SHA256SUMS 覆盖全部交付文件（含 out/ 和最终 PROGRESS，清单自身除外）及指定 Windows 报告。原 synthetic 输出不算真实结果，未进入本次汇总。

以下全部对象的异常末行均为同一个 TypeError；完整 traceback 保存在各自日志，表内保留错误首行。

| 对象（dataset/subject/session/drop-run） | 状态 | 尝试次数 | 耗时 s | 峰值 KiB | 报错首行 |
|---|---|---:|---:|---:|---|
| ds003523/sub-018/ses-01/drop-None | failed | 1 | 4.935 | 898408 | Traceback (most recent call last): |
| ds003523/sub-018/ses-02/drop-None | failed | 1 | 4.777 | 850268 | Traceback (most recent call last): |
| ds003523/sub-044/ses-01/drop-None | failed | 1 | 5.192 | 902776 | Traceback (most recent call last): |
| ds003523/sub-059/ses-01/drop-None | failed | 1 | 5.027 | 918060 | Traceback (most recent call last): |
| ds003523/sub-059/ses-02/drop-None | failed | 1 | 4.899 | 876412 | Traceback (most recent call last): |
| ds003523/sub-081/ses-01/drop-None | failed | 1 | 4.878 | 851832 | Traceback (most recent call last): |
| ds003523/sub-081/ses-02/drop-None | failed | 1 | 4.989 | 880356 | Traceback (most recent call last): |
| ds004117/sub-009/ses-01/drop-None | failed | 1 | 8.716 | 394556 | Traceback (most recent call last): |
| ds004117/sub-016/ses-01/drop-None | failed | 1 | 8.637 | 660628 | Traceback (most recent call last): |
| ds004117/sub-001/ses-01/drop-None | failed | 1 | 7.273 | 393836 | Traceback (most recent call last): |
| ds004117/sub-002/ses-01/drop-None | failed | 1 | 7.349 | 432380 | Traceback (most recent call last): |
| ds004117/sub-003/ses-01/drop-None | failed | 1 | 7.435 | 437684 | Traceback (most recent call last): |
| ds004117/sub-004/ses-01/drop-None | failed | 1 | 7.353 | 425668 | Traceback (most recent call last): |
| ds004117/sub-005/ses-01/drop-None | failed | 1 | 7.350 | 385528 | Traceback (most recent call last): |
| ds004117/sub-006/ses-01/drop-None | failed | 1 | 7.110 | 407244 | Traceback (most recent call last): |
| ds004117/sub-007/ses-01/drop-None | failed | 1 | 6.921 | 386168 | Traceback (most recent call last): |
| ds004117/sub-008/ses-01/drop-None | failed | 1 | 7.257 | 585216 | Traceback (most recent call last): |
| ds004117/sub-010/ses-01/drop-None | failed | 1 | 7.052 | 385268 | Traceback (most recent call last): |
| ds004117/sub-011/ses-01/drop-None | failed | 1 | 7.231 | 451660 | Traceback (most recent call last): |
| ds004117/sub-012/ses-01/drop-None | failed | 1 | 5.691 | 377476 | Traceback (most recent call last): |
| ds004117/sub-014/ses-01/drop-None | failed | 1 | 11.339 | 922580 | Traceback (most recent call last): |
| ds004117/sub-015/ses-01/drop-None | failed | 1 | 8.323 | 550520 | Traceback (most recent call last): |
| ds004117/sub-017/ses-01/drop-None | failed | 1 | 7.997 | 533964 | Traceback (most recent call last): |
| ds004117/sub-018/ses-01/drop-None | failed | 1 | 7.548 | 560664 | Traceback (most recent call last): |
| ds004117/sub-019/ses-01/drop-None | failed | 1 | 8.655 | 591996 | Traceback (most recent call last): |
| ds004117/sub-020/ses-01/drop-None | failed | 1 | 8.480 | 568168 | Traceback (most recent call last): |
| ds004117/sub-021/ses-01/drop-None | failed | 1 | 9.068 | 674456 | Traceback (most recent call last): |
| ds004117/sub-022/ses-01/drop-None | failed | 1 | 19.581 | 706896 | Traceback (most recent call last): |
| ds004117/sub-023/ses-01/drop-None | failed | 1 | 18.071 | 647096 | Traceback (most recent call last): |
| ds004117/sub-024/ses-01/drop-None | failed | 1 | 8.566 | 539736 | Traceback (most recent call last): |
| ds004117/sub-010/ses-01/drop-1 | failed | 1 | 5.827 | 383224 | Traceback (most recent call last): |
| ds004117/sub-022/ses-01/drop-4 | failed | 1 | 15.812 | 709032 | Traceback (most recent call last): |


## 第二阶段重跑记录（序列化修复）

派遣：<run-id>。状态 RUNNING；旧输出已逐文件核验后移到 out_attempt1/，不删除。本单每对象仅新增一次运行，历史第1次失败，本次第2次；原因是执行方JSON存盘序列化错误修复。

改动文件与函数：rep_session.py 的 write_json 内新增 numpy_default，并传给 json.dumps(default=...)；np.bool_→bool、np.integer→int、np.floating→float、np.ndarray→list。保持 allow_nan=False，未知对象继续报错；不舍入、不截断、不转数值字符串。超出Python float精度的NumPy扩展浮点拒绝无损转换，避免静默损失。rep_aggregate.py 未改。全部其他会话计算的AST一致，汇总文件逐字节一致，证据 checks/rerun/scope_verification.json。

驱动层 run_stage2.py：载入第1次历史但将新输出标为待重跑；本单限制每对象一次新尝试，历史和本次耗时分开；进度包括失败对象已尝试状态、账本哈希；每对象结束写一行工程日志。未改会话计算或汇总命令。完整驱动和测试差异分别在 checks/rerun/run_stage2.py.diff、test_replication.py.diff。

| 文件 | 改前SHA256 | 改后SHA256 |
|---|---|---|
| rep_session.py | 94891899469ef803abd11d42f85f757b9ef7140385b4e0db7b62fff1c0d6f4e1 | 2f1e5b9ccff7478f7551d74065bfe45a55e377ac79c4b03103beee6e9cb9bb81 |
| rep_aggregate.py | 327cc6bb2d6ee098de5e3aa4e30aa9c2f4f98c2f8049a3e10cdf44ecbb83146d | 327cc6bb2d6ee098de5e3aa4e30aa9c2f4f98c2f8049a3e10cdf44ecbb83146d |

写出函数改前改后diff：

```diff
--- rep_session.py (before)
+++ rep_session.py (after)
@@ -51 +51,16 @@
-    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf-8")
+    def numpy_default(value):
+        if isinstance(value, np.bool_):
+            return bool(value)
+        if isinstance(value, np.integer):
+            return int(value)
+        if isinstance(value, np.floating):
+            native = float(value)
+            if np.isfinite(value) and value != native:
+                raise TypeError("NumPy floating value cannot be represented losslessly as Python float")
+            return native
+        if isinstance(value, np.ndarray):
+            return value.tolist()
+        raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")
+
+    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False,
+                              default=numpy_default)+"\n", encoding="utf-8")
```

验证：新增两项测试在修改前均复现 TypeError；修改后2/2通过。全套会话14项通过；第一阶段 --selftest --selftest-output 完整合成写出成功；汇总合成自测通过。浮点按IEEE754字节相等验证（包括负零）、整数精确相等、布尔和数组递归核验原生类型，同时验证NaN与未知对象仍拒绝。日志见 checks/rerun/tests_before.log、tests_after.log、synthetic_write.log、aggregate_selftest.log。合成结果只在 checks/rerun/synthetic_session.json，不进入真实汇总。

解释器与依赖：/usr/bin/python3.12；3.12.3 (main, Aug 31 2026, 10:18:26) [GCC 13.3.0]；numpy 2.4.6、scipy 1.17.1、scikit-learn 1.9.1、mne 1.13.2。沿用第一阶段解释器补丁版本差，未安装或修改环境。

本单前置读取命令遇到一次PowerShell/WSL引号错误，发生在任何真实计算前；改用UTF-8 Base64传送bash文本，未增加会话尝试。另有一次工具编排序列化错误，在任何命令执行前纠正。


实际命令（从WSL仓库根；测试输出分别重定向至所列日志）：

```bash
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR=/tmp/m15-stage2-<run-id>
export PYTHONPATH=<RUNNER_DIR>/venvs/eeg/lib/python3.12/site-packages:$PWD/replications/m15-codex
/usr/bin/python3.12 -m unittest test_replication.SessionTests.test_numpy_json_roundtrip_lossless test_replication.SessionTests.test_complete_synthetic_json_write
/usr/bin/python3.12 replications/m15-codex/rep_session.py --selftest --selftest-output replications/m15-codex/checks/rerun/synthetic_session.json
/usr/bin/python3.12 replications/m15-codex/rep_aggregate.py --selftest
bash -n replications/m15-codex/stage2.sh
```

实际后台提交（PowerShell；只提交一次）：

```powershell
wsl -e bash -lc "cd <PROJECT_ROOT> || exit 9; export M15_REPO=<PROJECT_ROOT> M15_DATA_PARENT=<DATA_DIR>/openneuro M15_OUT=<PROJECT_ROOT>/replications/m15-codex/out M15_MANIFEST=<PROJECT_ROOT>/replications/m15-codex/metadata_manifest.json M15_PYTHON=/usr/bin/python3.12 PYTHONPATH=<RUNNER_DIR>/venvs/eeg/lib/python3.12/site-packages TMPDIR=/tmp/m15-stage2-<run-id>; setsid -f bash <PROJECT_ROOT>/replications/m15-codex/stage2.sh > <PROJECT_ROOT>/replications/m15-codex/out/stage2.log 2>&1 < /dev/null"
```

stage2.sh设数值库单线程，串行控制器每次wait4等待一个会话后才启动下一个；实际会话与汇总命令见run_stage2.py和out/stage2_jobs.json。聚合使用原rep_aggregate.py：ds003523/dev_prerun、ds004117/dev_prerun、ds004117/confirm，及两个分别去run的确认集汇总；未提供参照宽度，沿用缺参照输入的未评估状态。没有读正式结果或作比较。

最终状态DONE：done 31、excluded 1、failed 0。本单32对象各新增1次，累计均为2次；第一次为序列化失败，不算结构排除。未复用旧会话结果。新结果逐文件做身份、实现哈希、线程设置与原校验器完整性验证；五份汇总已生成并验证JSON可解析，只交付文件，不展示其中数值。

开始UTC：2026-11-11T02:18:05.732923+00:00；结束UTC：2026-11-11T02:22:48.944010+00:00；控制器耗时283.211 s；本单单会话最高峰值921888 KiB。表内耗时与峰值只算本单第2次，历史第1次原始计量保留在attempts[0]；峰值为Linux wait4子进程ru_maxrss，不是整机用量。

后台控制PID：1062813；Linux start_ticks：3978006。提交后另开WSL调用核对启动时间、start_ticks和命令行，运行中再次核验身份及日志/账本mtime推进；结束后同身份进程不存在。证据checks/rerun/process_checks.json、out/stage2_controller.json。PROGRESS.md运行中逐对象更新；最终无未尝试对象。

数据路径只读使用，无下载；ds003523只运行指定开发会话，没有运行其确认集。TMPDIR为WSL的/tmp/m15-stage2-<run-id>；Windows辅助脚本仅在<RUNS_DIR>/<run-id>/work。未修改系统环境、未写Modal启动层、未使用runner或Modal；本月Modal花费未查。未提交git。WSL项目无可用CodeGraph索引/MCP，本单仅查本任务目录源码，不初始化或读取其他复现代码。

| 对象（dataset/subject/session/drop-run） | 状态 | 历史尝试 | 本单新增 | 累计尝试 | 本次耗时 s | 本次峰值 KiB | 排除原因码与 k / 报错首行 |
|---|---|---:|---:|---:|---:|---:|---|
| ds003523/sub-018/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 5.196 | 898812 | — |
| ds003523/sub-018/ses-02/drop-None | done | 1（存盘失败） | 1 | 2 | 5.057 | 850360 | — |
| ds003523/sub-044/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 5.181 | 903216 | — |
| ds003523/sub-059/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 5.149 | 918260 | — |
| ds003523/sub-059/ses-02/drop-None | done | 1（存盘失败） | 1 | 2 | 4.884 | 876360 | — |
| ds003523/sub-081/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 5.400 | 852064 | — |
| ds003523/sub-081/ses-02/drop-None | done | 1（存盘失败） | 1 | 2 | 5.486 | 880292 | — |
| ds004117/sub-009/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 7.698 | 395396 | — |
| ds004117/sub-016/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 8.889 | 659164 | — |
| ds004117/sub-001/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 7.492 | 392888 | — |
| ds004117/sub-002/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 7.525 | 432360 | — |
| ds004117/sub-003/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 7.943 | 437652 | — |
| ds004117/sub-004/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 8.179 | 423900 | — |
| ds004117/sub-005/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 7.381 | 387640 | — |
| ds004117/sub-006/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 7.175 | 409856 | — |
| ds004117/sub-007/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 7.438 | 383828 | — |
| ds004117/sub-008/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 7.714 | 585256 | — |
| ds004117/sub-010/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 7.986 | 384676 | — |
| ds004117/sub-011/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 8.232 | 451372 | — |
| ds004117/sub-012/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 5.963 | 378756 | — |
| ds004117/sub-014/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 12.102 | 921888 | — |
| ds004117/sub-015/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 8.806 | 550292 | — |
| ds004117/sub-017/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 8.191 | 533232 | — |
| ds004117/sub-018/ses-01/drop-None | excluded | 1（存盘失败） | 1 | 2 | 6.833 | 561100 | k_below_4; k=0 |
| ds004117/sub-019/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 9.095 | 590900 | — |
| ds004117/sub-020/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 8.879 | 568584 | — |
| ds004117/sub-021/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 8.901 | 674716 | — |
| ds004117/sub-022/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 19.313 | 709760 | — |
| ds004117/sub-023/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 18.107 | 646828 | — |
| ds004117/sub-024/ses-01/drop-None | done | 1（存盘失败） | 1 | 2 | 9.642 | 540324 | — |
| ds004117/sub-010/ses-01/drop-1 | done | 1（存盘失败） | 1 | 2 | 6.288 | 383008 | — |
| ds004117/sub-022/ses-01/drop-4 | done | 1（存盘失败） | 1 | 2 | 16.075 | 708976 | — |


验证证据：checks/rerun/verification.json；新增测试和合成写出日志见本节前文。第1次out/全部文件已移至out_attempt1/且逐文件哈希相同，保留清单checks/rerun/preserved_attempt1_files.json。stage2_jobs.json为out/账本的完整副本。SHA256SUMS覆盖本任务目录全部文件（包含旧输出、合成自测、日志与本交接）及本单Windows报告，清单自身不自哈希。历史清单保存在checks/rerun/attempt1_SHA256SUMS.txt，其旧out/路径需按out_attempt1/理解。

本单真实运行期间没有新增存盘、驱动或环境错误，未触发额外尝试。首轮新增测试的预期失败与运行前引号/工具编排错误已记录，不属于真实对象尝试。最终报告辅助脚本还出现一次JavaScript模板引号错误，在命令执行前已纠正，同样未启动任何对象。解释器实际版本为3.12.3 (main, Aug 31 2026, 10:18:26) [GCC 13.3.0]；与冻结环境的补丁版本差沿用第一阶段，未验证跨补丁位级一致性。本文只有工程状态，研究判断和正式方对照由Docker Claude接手。
