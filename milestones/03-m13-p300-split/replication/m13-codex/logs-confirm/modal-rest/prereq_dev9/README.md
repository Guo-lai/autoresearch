# M13 deviation 9 prerequisite drafts — review only

本目录不提供可直接 `modal run` 的 App。两个 Python 文件都没有顶层 Modal 资源创建、查找或提交；本单仅静态编译，不运行草案、不部署、不创建 Volume。

## 输入全量哈希门禁

`verify_huebner_inputs_draft.py` 接受 `--mne-data`、`--manifest`、`--trusted-manifest-sha256`，不写死执行机器的临时路径。可信清单是上级目录的 `huebner_local_full_hashes.tsv`，其 SHA-256 为 `ac69d4bee04bd290e60710cca057c6d8b2450ac406ffbabd4468ce61bff88dcc`。未来驱动应从可信本地副本传入这个指纹，不接受从云端数据包自己给出的指纹。

本次只读取哈希清单：无表头，461 行，459 个文件（153 `.eeg`、153 `.vhdr`、153 `.vmrk`），覆盖被试 2/3/4/5/6/8。另两行是 SHA 为空的目录项：第 325 行 `subject06/block_without_optical`、第 461 行 `subject08/presession`。本次仅用 exists/is_dir/is_file/is_symlink 核实这两项在原 MNE_DATA 下是普通目录，没有读取 EEG 数据。

未来执行顺序：下载/解压完成 → 固定并保护六个被试目录不再写入 → 对清单身份做 SHA-256 检查 → 遍历清单中每个相对路径，拒绝绝对路径、上级穿越、符号链接、重复项和被试范围外条目 → 对 459 个同名文件流式算 SHA-256 并逐项比较 → 对两条已知空 SHA 行只核验目录类型 → 对六个输入目录检查额外文件 → 全部通过才调用冻结分析函数。任一缺失、哈希不符、多出文件、目录类型不符或遍历错误都抛错，不可 catch 后继续。失败只报路径/错误类型，不打印数据、结果 JSON 或分数。

草案面向当前 Huebner 基准，不能直接用在其他数据集。它不验证 BrainVision 的文件引用解析，也不能单靠哈希解决检查后输入被其他进程修改的问题；后续整合要确保真正的加载路径与只读/冻结输入边界一致。未来若上游包多出辅助文件，草案会拒绝，不自行忽略。

## 单次分析与标记

`single_analysis_entry_draft.py` 的 `register_after_approval` 仅是后续整合接口，须显式传入经另行批准的 App、专用标记 Volume、固定 image 和原分析 callable；本单没有调用它。`retries=0`、`single_use_containers=True` 保留，`max_containers=1` 是减少并发的草案约束，不能当全局锁。没有 `range(attempt_start,3)`、分析循环、重试分支或驱动自动补跑。Huebner 草案每次入口只调用原分析 callable 一次。

入口第一件应用层动作是构造身份并以 `open('x')` 写唯一开始标记，再 `flush`/`fsync`/关闭文件并显式 `Volume.commit()`；commit 未成功便不会进入哈希门禁或分析。身份及文件名包含 dataset、subject、Modal call ID、容器 ID、UTC 时间和 UUID，文件内容另含 execution_key。哈希门禁通过后提交 `analysis_entered` 标记，随后只调用一次分析；正常返回或可捕获异常均写 `end`，只含 state/error_type。包装器不返回分数；原 callable 的 stdout 与内部重试行为尚须复核，不能凭包装器宣称已解决。

计数时先等待所有执行静止并 reload 标记 Volume，以同一 execution_key 的 (dataset, subject) 分组：start 数=已持久化入口次数；analysis_entered 数=允许进入分析的次数上界；completed end 数=已记录完成次数。某组出现第二个 start 即保留重复入口证据，不删除、不覆盖、不挑第一次或最后一次结果。start 无 end 是中断/异常线索；start 存在不等于分析实际运行。analysis_entered 提交后、真正调用分析前仍有崩溃窗口，故它也不是数学运算次数的精确证明。

同一输入因平台抢占/崩溃在新容器再次执行并走到标记 commit，会留下第二个 start（即使 call ID 相同，container/time/UUID 仍不同）。但无法记录进入用户代码之前的启动失败、首个 start commit 前的抢占、Volume 提交失败且无持久记录的入口，也不能保证暴力终止会运行 finally。Volume 并非 WORM：x 模式只保证当前挂载视图不覆盖，唯一名字规避跨容器同名冲突；不能阻止外部删除/改写，也不能充当跨容器原子锁。没有独立平台日志时不能据此保证 exactly once，不能回推旧运行的精确次数。本单不访问平台日志，也不补跑。

## 官方依据（本单通过后台 ego-browser 实时读取）

- [Preemption](https://modal.com/docs/guide/preemption): “If a preemption event interrupts a running Function, Modal will gracefully terminate the Function and restart it on the same input.”
- [Failures and retries — Container crashes](https://modal.com/docs/guide/retries#container-crashes): 原句片段 “Modal will reschedule the container and any work it was currently assigned.” 同页还说明临时 App 在达到失败率上限前重试，已部署 App 的容器崩溃持续重试并退避；这是容器调度层的行为，与代码异常的 retries 配置分开。
- [App.function 参数](https://modal.com/docs/reference/modal.App#function): `single_use_containers` 原句 “When True, containers will shut down after handling a single input.” `retries` 表示单个输入失败时的重试数。single_use 只约束一个容器处理的输入数，不排除同一输入换容器再执行。
- 因此 `retries=0 + single_use_containers=True` **仍可能被平台重跑**：此判断是对以上抢占、崩溃和参数定义的综合推论。未查到这两个参数组合能禁止平台重调度的官方保证。
- [current_function_call_id](https://modal.com/docs/reference/modal.current_function_call_id): 当前输入的函数调用 ID；[Environment variables](https://modal.com/docs/guide/environment_variables): `MODAL_TASK_ID` 是运行 Function/Sandbox 的容器 ID。
- [Volumes](https://modal.com/docs/guide/volumes#volume-commits-and-reloads): 变更要 commit 才对其他容器可见，观察端需 reload；同页 [Concurrent modification](https://modal.com/docs/guide/volumes#concurrent-modification) 说明同一文件并发修改采用 last-write-wins，且不支持分布式文件锁。

不在本单选择 `nonpreemptible` 或任何付费替代方案；该选项不等于禁止所有崩溃重调度。本目录仅供 Docker Claude 交独立复核、另记偏离后决定下一步。
