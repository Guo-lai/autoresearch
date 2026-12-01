# M13 登记驱动的独立复现

本实现仅据冻结登记重写，用于正式结果出来后逐被试比对，不提供科研结论。没有读取、导入或执行原 audit.py / splits.py / stats.py / aggregate.py / tests_*.py / prerun_gate.py，也没有打开原 devprerun、formal、prerun 或结果文件。首次 git status 仅显示既有改动的路径，未读取其内容。

登记：`<PROJECT_ROOT>/m13-p300-split/PREREGISTRATION.md`，SHA-256：
`ed0ed0aec0be3f5bfd1e936ab4806ae442b1ba085ef6096d338595e5771df542`，与 FROZEN.json 的登记条目一致。FROZEN.json 仅核对冻结身份，不核对或打开原实现。
本次未用 PRIOR_ART、structure_out*.json。环境说明及已安装 MOABB/pyriemann/sklearn 的接口和加载代码属于依赖核对，不是原 M13 实现。没有初始化 CodeGraph、安装依赖或修改环境设置。

## 运行

工作目录是仓库根。WSL 侧使用系统 Python，不能直接用 runner venv 的坏解释器链接。

```bash
cd <PROJECT_ROOT>
export PYTHONPATH=<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages
export PYTHONDONTWRITEBYTECODE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1
export MNE_DATA=<DATA_DIR>/mne_data
export MOABB_DOWNLOAD_PROVIDER=upstream
python3 replications/m13-codex/rep_aggregate.py --selftest
python3 replications/m13-codex/rep_audit.py --selftest
/usr/bin/time -v python3.12 replications/m13-codex/rep_audit.py BNCI2014_008 1 replications/m13-codex/smoke-BNCI2014_008-1.json --null
/usr/bin/time -v python3.12 replications/m13-codex/rep_audit.py BNCI2014_009 1 replications/m13-codex/smoke-BNCI2014_009-1.json --null
```

Windows 入口使用 `wsl -e bash -lc "<命令>"`；含复杂引号时在获准 work 目录保存脚本，再经 base64 传入 bash，避免 PowerShell/native 参数转义改变命令。两个被试串行运行，不运行任何确认集被试。程序内还强制数值库单线程、禁止 socket 联网与子进程、拒绝对复现目录和本任务 work 以外路径的写入。缺数据会输出 job_error 并退出，不能进入排除分支。MNE 临时目录经 TMPDIR 指向本任务 work；MNE_DONTWRITE_HOME=true，不写用户的 MNE 配置。MNE/MOABB 缓存不启用。

后续正式对数时用显式输入路径，不递归扫描目录：
```bash
python3 replications/m13-codex/rep_aggregate.py <独立实现的确认集JSON逐个列出> --missing <缺失清单JSON> --output <获准路径>/independent-aggregate.json
```

默认预期全部六个登记数据集的确认集（subject 2..N）。`--datasets` 仅用于明确的子集/降级报告，不能据此声称完整登记已履行。缺失清单格式：
`[{"dataset":"BI2013a","subject":2,"reason":"三次失败及作业证据位置"}]`。
这里的输入必须是本实现 schema，不接收原正式实现的 JSON，也没有做两套结果的字段映射；应由 Docker Claude 审阅后写显式转换/对照。没有读取或猜测正式 schema。

## 输出键与对数顺序

- 顶层 `schema=m13-independent-v1`；记录登记 hash、实现自身 hash、版本、cv_seeds=[0,1,2,3,4]、dataset、subject、mode、status、flags、耗时、峰值 RSS。
- `mode=development` 表示开发被试 1，汇总器拒收；其余为 confirmation。mode 只是输出身份，不能代替正式运行授权。
- `sessions[].run_checks`：逐 run 的 A/B/C 排除理由、事件数、试次数、边界阈值、最小边界间隔、gap_ge_win；`status=excluded` 的会话保留在记录中。
- `sessions[].analysis.seeds[P1|P2]["0".."4"][R|C|RG|Rm|R3|C3]`：每种子每臂的折 AUC、within_auc、格数、平均训练量、测试覆盖试次数、逐折类别数、跳过/异常标记及单类预测记录。R3/C3 仅 009。
- `sessions[].analysis.results[P].auc[arm]`：折平均后种子平均；`within_auc` 为每种子内全部测试折×试次格等权后种子平均。
- `subject_results[P].auc[arm]`：会话等权平均；RG/Rm 只取有效会话。主 R/C 不能用缺失值缩减会话集合。
- `subject_results[P].delta.R_minus_C`：主 Δ；`within_R_minus_C`：字符内 Δ；`Rm_minus_RG`：时间邻近剔除效应；`R3_minus_C3`：009 三折差。全部先作会话内配对差，再平均，避免错配会话。
- `null.subject_results[P].R/C/delta`：每会话五抽平均后会话平均；`null.session_status` 必须与真实数据一致；细节在 `sessions[].null.repetitions_detail`，包含重抽次数。开发集负对照不套确认集的合并判据。
- 汇总输出 `main[P].per_dataset / pooled`、`secondary[P][contrast]`、`negative_control`、`missing`、`excluded` 和 `subject_table`；区间键 `ci975=[L,U]`。不足三数据集不出主合并结论；次分析不带判定类别。
- 出现对照异常时输出状态、负对照和缺失清单，主估计和次分析置 null，等待排查，不自动决定放行。只单独报告的数据集异常只在该数据集标记。作业错误以退出码 2 拒绝判定。
- 推荐逐被试先核对会话/run 排除集合、采样率/窗口、每折样本量，再对 R/C 与 Δ，最后看 RG/Rm、字符内与 null。随机序列或 P2 重采样若不同，需要先统一下列约定再要求数值逐位相等。

## 登记歧义与本实现选择

以下都是实现读法声明，不回查原代码、不改冻结登记。若影响研究取舍，由 Docker Claude 提请用户，不据差异自动认定原实现错误。

| 登记位置 | 两种可能读法 | 本实现选择 |
|---|---|---|
| §3，27–33行，按 epoch 恢复试次 | 原始事件分组后再删 epoch；或 MOABB 保留 epoch 排序后分组 | 后者；沿用登记已声明的“未逐一核对原始事件数”局限，不声称排除了所有丢 epoch 情形 |
| §3 B，30行，ISI 中位数 | 包括所有相邻事件间隔；或先剔除跨试次长间隔 | 全 run 相邻间隔中位数，边界严格 > max(2.5×median,1.0) |
| §3诊断/§4 RG/§5表，36、44、55–60行，窗口长度 | tmax−tmin；或 n_times/sfreq（含最后采样点） | 后者，与登记约 1.004、0.805 s 的口径相容；不使用表中舍入数字作为运行阈值 |
| §3，37行 vs 160行，run 数字键 | 仅匹配开头数字；或提取首个数字串 | 用首个数字串，数字相同时字符串破平局；没有数字的在前。登记正文与修订注释略有差异，实际 run 均有数字 |
| §4 C，40–42行，随机数生成器 | RandomState；或 default_rng | RandomState(seed)，逐时间块 rng.permutation(k)，尾块取前 r 个折，k=5/敏感性3；五试次时仅折编号随种子变化，分区相同 |
| §4 C，42行，尾块随机分配 | 从 k 折均匀抽 r 折再排列；或折置换取前 r | 后者；两种分布一致但具体随机序列可能不同 |
| §4 Rm，45行，随机删除 | RNG 每折重置；或同种子跨折顺序消耗 | 每 seed 一个独立 RandomState(seed)，逐折按负类、正类无放回保留与 RG 同数，再按原 epoch 序号排序；不与 C 共用 RNG 状态 |
| §4 RG，44–45行，训练不足会话 | 仅对坏折置空后平均其余折；或整会话 RG/Rm 无值 | 整会话 RG/Rm 无值；其他臂保留。每个不足折均不拟合；其余折可留诊断，但不补入会话估计 |
| §5 P1，50行，未写其余默认参数 | 固定全部显式参数；或固定登记参数，其余按锁定库默认 | 后者，XdawnCovariances 的 xdawn_estimator、TangentSpace 度量、LR 迭代上限等用登记版本默认；Target 编码为1，NonTarget为0 |
| §5 P2，51行，“约32 Hz” | 精确 resample 到32；整数抽点；或整数因子抗混叠重采样 | 因子=max(1,round(sfreq/32))，scipy.signal.resample_poly(up=1,down=因子)，再拉平。1000Hz约32.258Hz；256/512Hz为32Hz。这可能使 P2 与另一套实现有系统差异，必须先比重采样约定 |
| §4训练拟合/§5 P2，46、51行 | 连降采样都每折构造；或无标签、无拟合的固定变换可提前算 | 固定抗混叠变换提前算；Scaler/LDA、Xdawn/TS/LR全部仅在训练折拟合；连续原始信号滤波仍使用 MOABB 默认 |
| §5，52行，Epochs vs array 单位 | Epochs 伏特直接使用；或遵循 MOABB array 微伏单位 | return_epochs 以取事件时间，数值乘1e6转微伏；P300默认滤波/时间窗、baseline=None，不自行改窗 |
| §2 Lee，22行，逐会话加载接口 | 手工改加载器；或用已安装类的 sessions 参数 | 后者，sessions=[1]后[2]，显式 train_run=True/test_run=True/resting_state=False；未在本任务对 Lee 的任何被试运行 |
| §6，66–67行，字符内格等权 | 全部种子所有格合并等权；或每种子内跨折格等权再种子等权 | 后者，沿用折→种子→会话的层级；明确不先对每折字符均值等权。R 各种子可用格数不同可能造成差别 |
| §6，69行，bootstrap具体序列 | 按重复逐一抽各数据集；或按数据集一次抽10000组 | 后者；数据集名字字典序，被试输入顺序在汇总前固定按subject排序；RandomState(20261108)；校正重抽均值相对原均值的离差，取1.25/98.75百分位，不用BCa |
| §6，77、80行，单数据集区间 | 把t/z乘在原值上；或乘在重抽离差上 | 与sqrt(n/(n−1))一起只乘离差；主合并不乘t/z。次分析仅剩一个合格数据集则使用其单数据集区间 |
| §6小样本，80、188行 | 1人也给区间；或只留被试值 | 0人无估计，1人只留subject_table，2–4人单独均值/区间，≥5才进合并；各数据集主Δ的1人情况也采用不造区间的保守读法 |
| §7，83行，未指定负对照随机种子 | 复用CV种子直接生成标签；或独立标签RNG | 独立 RandomState，初始seed=20261108+(subject−1)×100003+数据集序号×1009（顺序为SPEC定义顺序，008/009/BI2013a/003/Huebner/Lee）；同被试跨会话连续消耗，不重置；五抽分别用CV seed 0..4验证后拟合；每抽最多尝试10000次，否则作业错误 |
| §7重抽，83行，“正例数<5或>n−5” | 指会话全体；或每个测试折 | 会话全体限制，并对本抽实际R/C各折额外检查训练每类≥10、测试双类；不对测试折再要求每类≥5 |
| §7先排查，84行 | 异常仍输出主结果并警告；或暂缓主结果 | 后者；不替用户认定“查不到软件错误所以可放行”。自动汇总不提供绕过开关 |

## 验证范围与卡点

冻结身份、统计测试、划分/结构/排序/AUC/常数分数测试，以及 008/009 开发集完整拟合见下面原样日志。未运行 BI2013a、BNCI2015_003、Huebner2017、Lee2019_ERP；未读取任何确认集数据，未读取 Hinss2021 或 resources/final。其余四数据集真实加载和内存行为未在本次验证，不能说全数据集真实运行已通过。

卡点：正式输出尚未获准读取，尚未逐被试对数；随机序列、P2降采样、字符内跨种子权重等需 Docker Claude 在正式结果出来后先核对约定，再解释数值差异。本次不为追求一致去看原实现。已有 dirty 文件未修改，未 git add/commit。

## 原样验证日志

下面自动附录保留标准输出、标准错误和 /usr/bin/time -v 输出。第一次临时目录被保护阻止的失败也保留；修复仅是把 TMPDIR 指向获准 work 目录。初次成功后，补齐跨会话负对照 RNG 和实现 hash 元数据，再用最终脚本顺序重跑两个开发被试；最终 JSON 的实现 hash 应与 manifest 对上。AUC 仅写入独立 JSON，不在日志或本说明中解读。

### aggregate-selftest.log

```text
PASS known positive effect + exact CI
PASS known zero effect + equivalence
PASS single-dataset downgrade
PASS missing subject rejected / declared missing accepted
PASS strict category boundaries + small-sample t correction
PASS control OR gates + development/seed/version/flags/session guards
PASS equal dataset weights + secondary 0/1/2-4/5 subject gates
PASS dataset heterogeneity wording + individual-dataset negative-control gate
SELFTEST ALL PASS
```

### audit-selftest.log

```text
AUDIT SELFTEST PASS: A/B/C, empty, C blocks/tail, RG/Rm matching, cross-run isolation, AUC, constant scores
```

### smoke-008.log

```text
{"schema": "m13-independent-v1", "dataset": "BNCI2014_008", "subject": 1, "status": "job_error", "error_type": "FileNotFoundError", "error": "[Errno 2] No usable temporary directory found in ['/tmp', '/var/tmp', '/usr/tmp', '<PROJECT_ROOT>']"}
Traceback (most recent call last):
  File "<PROJECT_ROOT>/replications/m13-codex/rep_audit.py", line 417, in <module>
    main()
  File "<PROJECT_ROOT>/replications/m13-codex/rep_audit.py", line 403, in main
    result=execute(args.dataset,args.subject,args.null)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<PROJECT_ROOT>/replications/m13-codex/rep_audit.py", line 312, in execute
    for sid,x,y,r,t,sf,win,tmin,tmax in loaded_sessions(name,subject):
  File "<PROJECT_ROOT>/replications/m13-codex/rep_audit.py", line 261, in loaded_sessions
    import mne
  File "<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/mne/__init__.py", line 38, in <module>
    set_log_level(None, False)
  File "<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/mne/utils/_logging.py", line 211, in set_log_level
    verbose = _parse_verbose(verbose)
              ^^^^^^^^^^^^^^^^^^^^^^^
  File "<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/mne/utils/_logging.py", line 231, in _parse_verbose
    verbose = get_config("MNE_LOGGING_LEVEL", "INFO")
              ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/mne/utils/config.py", line 371, in get_config
    config_path = get_config_path(home_dir=home_dir)
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/mne/utils/config.py", line 321, in get_config_path
    val = op.join(_get_extra_data_path(home_dir=home_dir), "mne-python.json")
                  ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/mne/utils/config.py", line 524, in _get_extra_data_path
    _temp_home_dir = tempfile.mkdtemp()
                     ^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 512, in mkdtemp
    prefix, suffix, dir, output_type = _sanitize_params(prefix, suffix, dir)
                                       ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 265, in _sanitize_params
    dir = gettempdir()
          ^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 454, in gettempdir
    return _os.fsdecode(_gettempdir())
                        ^^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 447, in _gettempdir
    tempdir = _get_default_tempdir()
              ^^^^^^^^^^^^^^^^^^^^^^
  File "/usr/lib/python3.12/tempfile.py", line 362, in _get_default_tempdir
    raise FileNotFoundError(_errno.ENOENT,
FileNotFoundError: [Errno 2] No usable temporary directory found in ['/tmp', '/var/tmp', '/usr/tmp', '<PROJECT_ROOT>']
Command exited with non-zero status 1
	Command being timed: "python3.12 replications/m13-codex/rep_audit.py BNCI2014_008 1 replications/m13-codex/smoke-BNCI2014_008-1.json --null"
	User time (seconds): 0.97
	System time (seconds): 0.11
	Percent of CPU this job got: 98%
	Elapsed (wall clock) time (h:mm:ss or m:ss): 0:01.11
	Average shared text size (kbytes): 0
	Average unshared data size (kbytes): 0
	Average stack size (kbytes): 0
	Average total size (kbytes): 0
	Maximum resident set size (kbytes): 204816
	Average resident set size (kbytes): 0
	Major (requiring I/O) page faults: 0
	Minor (reclaiming a frame) page faults: 39491
	Voluntary context switches: 110
	Involuntary context switches: 8
	Swaps: 0
	File system inputs: 480
	File system outputs: 8
	Socket messages sent: 0
	Socket messages received: 0
	Signals delivered: 0
	Page size (bytes): 4096
	Exit status: 1
```

### smoke-008-retry1.log

```text
<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/moabb/datasets/bnci/base.py:494: FutureWarning: Montage name 'standard_1005' is deprecated and will be removed in MNE 1.14. Use 'colin27_1005' instead.
  montage = make_standard_montage("standard_1005")
session=0 epochs=4200 trials=35
completed real seed=0
completed real seed=1
completed real seed=2
completed real seed=3
completed real seed=4
completed null repetition=0
completed null repetition=1
completed null repetition=2
completed null repetition=3
completed null repetition=4
{"dataset": "BNCI2014_008", "subject": 1, "status": "ok", "flags": [], "elapsed_s": 186.90928422502475, "peak_rss_kib": 752696, "output": "<PROJECT_ROOT>/replications/m13-codex/smoke-BNCI2014_008-1.json"}
	Command being timed: "python3.12 replications/m13-codex/rep_audit.py BNCI2014_008 1 replications/m13-codex/smoke-BNCI2014_008-1.json --null"
	User time (seconds): 174.10
	System time (seconds): 13.81
	Percent of CPU this job got: 99%
	Elapsed (wall clock) time (h:mm:ss or m:ss): 3:08.14
	Average shared text size (kbytes): 0
	Average unshared data size (kbytes): 0
	Average stack size (kbytes): 0
	Average total size (kbytes): 0
	Maximum resident set size (kbytes): 752696
	Average resident set size (kbytes): 0
	Major (requiring I/O) page faults: 56
	Minor (reclaiming a frame) page faults: 6944210
	Voluntary context switches: 484
	Involuntary context switches: 1194
	Swaps: 0
	File system inputs: 22088
	File system outputs: 288
	Socket messages sent: 0
	Socket messages received: 0
	Signals delivered: 0
	Page size (bytes): 4096
	Exit status: 0
```

### smoke-008-final.log

```text
<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/moabb/datasets/bnci/base.py:494: FutureWarning: Montage name 'standard_1005' is deprecated and will be removed in MNE 1.14. Use 'colin27_1005' instead.
  montage = make_standard_montage("standard_1005")
session=0 epochs=4200 trials=35
completed real seed=0
completed real seed=1
completed real seed=2
completed real seed=3
completed real seed=4
completed null repetition=0
completed null repetition=1
completed null repetition=2
completed null repetition=3
completed null repetition=4
{"dataset": "BNCI2014_008", "subject": 1, "status": "ok", "flags": [], "elapsed_s": 184.95127215899993, "peak_rss_kib": 753044, "output": "<PROJECT_ROOT>/replications/m13-codex/smoke-BNCI2014_008-1.json"}
	Command being timed: "python3.12 replications/m13-codex/rep_audit.py BNCI2014_008 1 replications/m13-codex/smoke-BNCI2014_008-1.json --null"
	User time (seconds): 175.73
	System time (seconds): 10.29
	Percent of CPU this job got: 99%
	Elapsed (wall clock) time (h:mm:ss or m:ss): 3:06.20
	Average shared text size (kbytes): 0
	Average unshared data size (kbytes): 0
	Average stack size (kbytes): 0
	Average total size (kbytes): 0
	Maximum resident set size (kbytes): 753044
	Average resident set size (kbytes): 0
	Major (requiring I/O) page faults: 0
	Minor (reclaiming a frame) page faults: 3332909
	Voluntary context switches: 176
	Involuntary context switches: 1374
	Swaps: 0
	File system inputs: 0
	File system outputs: 288
	Socket messages sent: 0
	Socket messages received: 0
	Signals delivered: 0
	Page size (bytes): 4096
	Exit status: 0
```

### smoke-009-final.log

```text
<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/moabb/datasets/bnci/base.py:494: FutureWarning: Montage name 'standard_1005' is deprecated and will be removed in MNE 1.14. Use 'colin27_1005' instead.
  montage = make_standard_montage("standard_1005")
<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/moabb/datasets/bnci/base.py:494: FutureWarning: Montage name 'standard_1005' is deprecated and will be removed in MNE 1.14. Use 'colin27_1005' instead.
  montage = make_standard_montage("standard_1005")
<RUNNER_DIR>/venvs/moabb/lib/python3.12/site-packages/moabb/datasets/bnci/base.py:494: FutureWarning: Montage name 'standard_1005' is deprecated and will be removed in MNE 1.14. Use 'colin27_1005' instead.
  montage = make_standard_montage("standard_1005")
session=0 epochs=576 trials=6
completed real seed=0
completed real seed=1
completed real seed=2
completed real seed=3
completed real seed=4
completed null repetition=0
completed null repetition=1
completed null repetition=2
completed null repetition=3
completed null repetition=4
session=1 epochs=576 trials=6
completed real seed=0
completed real seed=1
completed real seed=2
completed real seed=3
completed real seed=4
completed null repetition=0
completed null repetition=1
completed null repetition=2
completed null repetition=3
completed null repetition=4
session=2 epochs=576 trials=6
completed real seed=0
completed real seed=1
completed real seed=2
completed real seed=3
completed real seed=4
completed null repetition=0
completed null repetition=1
completed null repetition=2
completed null repetition=3
completed null repetition=4
{"dataset": "BNCI2014_009", "subject": 1, "status": "ok", "flags": [], "elapsed_s": 108.6201105809887, "peak_rss_kib": 416360, "output": "<PROJECT_ROOT>/replications/m13-codex/smoke-BNCI2014_009-1.json"}
	Command being timed: "python3.12 replications/m13-codex/rep_audit.py BNCI2014_009 1 replications/m13-codex/smoke-BNCI2014_009-1.json --null"
	User time (seconds): 109.09
	System time (seconds): 0.70
	Percent of CPU this job got: 99%
	Elapsed (wall clock) time (h:mm:ss or m:ss): 1:49.87
	Average shared text size (kbytes): 0
	Average unshared data size (kbytes): 0
	Average stack size (kbytes): 0
	Average total size (kbytes): 0
	Maximum resident set size (kbytes): 416360
	Average resident set size (kbytes): 0
	Major (requiring I/O) page faults: 1
	Minor (reclaiming a frame) page faults: 114134
	Voluntary context switches: 239
	Involuntary context switches: 595
	Swaps: 0
	File system inputs: 36208
	File system outputs: 1032
	Socket messages sent: 0
	Socket messages received: 0
	Signals delivered: 0
	Page size (bytes): 4096
	Exit status: 0
```

### final-validation.log

```text
rep_audit.py AST PASS sha256=f898e854923efd72e88a1461b14af1d1ffd7709aba7b631ae5d5b7095f2aaec4
rep_aggregate.py AST PASS sha256=9f63c771748e6b7e82bbab182b7f81ddbbf60ef7a66a8839dc1832e6209a28c2
versions {'mne': '1.13.2', 'moabb': '1.7.2', 'scikit-learn': '1.9.1', 'pyriemann': '0.12', 'numpy': '2.5.4', 'scipy': '1.18.1'}
BNCI2014_008 subject=1 sessions=1 real_folds=200 null_folds=100 flags=0 provenance/finiteness/paired-delta/development-rejection PASS wall_analysis_s=184.95127215899993 peak_rss_kib=753044
BNCI2014_009 subject=1 sessions=3 real_folds=780 null_folds=300 flags=0 provenance/finiteness/paired-delta/development-rejection PASS wall_analysis_s=108.6201105809887 peak_rss_kib=416360
GUARD outside-write blocked PASS
GUARD network blocked PASS
FINAL VALIDATION ALL PASS
```

## 执行偏离（Docker Claude，11-09 07:1x UTC+8）

- 确认集第一轮 BI2013a 被试 2–24 全部 rc=1：MOABB 的 BI2013a 加载器经 `mne.utils.config._open_lock` 读 meta.yml 时要写 `meta.yml.lock`（共享数据目录），被本实现的写保护拦下。冒烟只做了 BNCI2014_008/009，没覆盖到。
- 处理：`logs-confirm/nolock_launch.py` 把 `mne.utils.config._use_filelock` 置 False 后用 runpy 原样执行 rep_audit.py（文件与哈希不变，分析逻辑不变）；`logs-confirm/run_confirm_bi2013a.sh` 等第一轮循环结束后只补跑 BI2013a。
- 验证（容器内、开发被试 1、临时目录改到输出根下，仅为测试）：不加启动器 rc=1 同样报 PermissionError；加启动器 rc=0，status=ok，implementation_sha256 不变。未查看任何分数。
- 同一加载路径还见于 Zhou2016 与 bids_interface；Lee2019_ERP 不经此路径。
