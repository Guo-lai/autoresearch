# M15 盲复现第一阶段交接

状态：DONE
最后更新时间（UTC）：2026-11-10T19:33:09.706687+00:00
派遣：<run-id>
范围：仅第一阶段完成；第二阶段未开始，必须另派续单。

## 已完成的步骤

1. 核对冻结登记与名单哈希，独立读取允许文本；未打开正式实现或既有结果内容。
2. 独立会话与汇总代码，包含结构准入、确定性构造、两种 CV、置换、直接检查和描述性诊断。
3. 合成会话 12 项测试、聚合自测、故意破坏校验的反例验证通过；访问与写入审计通过。
4. 生成 92 个事件表及通道文本的元数据清单；所有真实 EEG 读取均留待第二阶段。
5. README 包含歧义选择、环境修复、自测原样输出和第二阶段命令；第二阶段脚本仅语法检查、未执行。

## 未完成的对象清单

已完成真实对象：无（本阶段禁止）。未完成如下；不能据元数据清单认定最终结构资格。

- ds003523 / dev_prerun / sub-018：ses-01, ses-02 全部未运行
- ds003523 / dev_prerun / sub-044：ses-01 全部未运行
- ds003523 / dev_prerun / sub-059：ses-01, ses-02 全部未运行
- ds003523 / dev_prerun / sub-081：ses-01, ses-02 全部未运行
- ds004117 / dev_prerun / sub-009：ses-01 全部未运行
- ds004117 / dev_prerun / sub-016：ses-01 全部未运行
- ds004117 / confirm / sub-001：ses-01 全部未运行
- ds004117 / confirm / sub-002：ses-01 全部未运行
- ds004117 / confirm / sub-003：ses-01 全部未运行
- ds004117 / confirm / sub-004：ses-01 全部未运行
- ds004117 / confirm / sub-005：ses-01 全部未运行
- ds004117 / confirm / sub-006：ses-01 全部未运行
- ds004117 / confirm / sub-007：ses-01 全部未运行
- ds004117 / confirm / sub-008：ses-01 全部未运行
- ds004117 / confirm / sub-010：ses-01 全部未运行
- ds004117 / confirm / sub-011：ses-01 全部未运行
- ds004117 / confirm / sub-012：ses-01 全部未运行
- ds004117 / confirm / sub-014：ses-01 全部未运行
- ds004117 / confirm / sub-015：ses-01 全部未运行
- ds004117 / confirm / sub-017：ses-01 全部未运行
- ds004117 / confirm / sub-018：ses-01 全部未运行
- ds004117 / confirm / sub-019：ses-01 全部未运行
- ds004117 / confirm / sub-020：ses-01 全部未运行
- ds004117 / confirm / sub-021：ses-01 全部未运行
- ds004117 / confirm / sub-022：ses-01 全部未运行
- ds004117 / confirm / sub-023：ses-01 全部未运行
- ds004117 / confirm / sub-024：ses-01 全部未运行
- ds004117 / sub-010 / ses-01：去 run-1 未运行
- ds004117 / sub-022 / ses-01：去 run-4 未运行

## 产物路径与 sha256

根目录：<PROJECT_ROOT>/replications/m15-codex
每个交付文件的相对路径与 SHA-256 见 SHA256SUMS；该清单不自哈希，也不包含本 PROGRESS.md，避免自引用。工程报告另外记录本文件的哈希。

- <PROJECT_ROOT>/replications/m15-codex/README.md：2b9560daee0c6fa3d4417477dd903977eded59271c0457bc28e407d917f436e4
- <PROJECT_ROOT>/replications/m15-codex/checks/access_audit.json：d69cb23d317d53dfc73d7e0ba2f8da75fcad2aad0e7fffefb2db47214eb4fbda
- <PROJECT_ROOT>/replications/m15-codex/checks/aggregate_selftest.log：227d63896f73d08b7d44e16587b2509e390570432405270a4a55a8b6f536b520
- <PROJECT_ROOT>/replications/m15-codex/checks/mutation_verification.log：3cac79adb246abc2c87fd295f6c5001c719e302757663fc4db55cac8a583961b
- <PROJECT_ROOT>/replications/m15-codex/checks/session_selftest.log：79c15cec2d200ff5839e66b7e4aa68c739bc01a84a1179686e391d727e4441e0
- <PROJECT_ROOT>/replications/m15-codex/checks/verification.log：e31a7371dee8404f30a58da009f5731429931d40f280a18de5b43917470e3b19
- <PROJECT_ROOT>/replications/m15-codex/checks/verify_phase1.py：faa87f3d68999a609d524d499e283b17ef5e59b0b55447bf8ebb20a156d5b10a
- <PROJECT_ROOT>/replications/m15-codex/metadata_manifest.json：6c79b753d6bcd79c99574e501c0e5e8efd3b283aa58b00806fbcf4300edf5d96
- <PROJECT_ROOT>/replications/m15-codex/metadata_manifest.py：55348195a3f2cfe5c3ae3e0355fbea1b0247505abec9740951c3db4d2e696cb4
- <PROJECT_ROOT>/replications/m15-codex/out/synthetic/session.json：990c842bd94ddabda5921f2727306dc88b1dffb020357160df7a346f2b9e3cf0
- <PROJECT_ROOT>/replications/m15-codex/rep_aggregate.py：327cc6bb2d6ee098de5e3aa4e30aa9c2f4f98c2f8049a3e10cdf44ecbb83146d
- <PROJECT_ROOT>/replications/m15-codex/rep_session.py：94891899469ef803abd11d42f85f757b9ef7140385b4e0db7b62fff1c0d6f4e1
- <PROJECT_ROOT>/replications/m15-codex/run_stage2.py：d1dc3d28c6995c932cd4fd912b5af086855a5e397d94ae3c864b78fe384923d7
- <PROJECT_ROOT>/replications/m15-codex/stage2.sh：232e0260ac5521e14dcb03a4ca3544c7fa7ea4267036b4be7daa09d88b4b20f4
- <PROJECT_ROOT>/replications/m15-codex/test_replication.py：9097e23465eca9dba5b94fa6569163729a86f3ff0080cb5744906f6bdf16256a

## 外部资源状态

- Modal：未使用；调用编号、Volume 及删除状态均不适用；本月 Modal 花费：未查。
- runner：未提交；WSL 后台长任务：未启动；无本单待取回的后台 PID 或日志。
- 数值库单线程；HF_HUB_OFFLINE=1；未下载数据。
- 原 venv Python 链接坏；系统 Python 3.12.3 + 原 site-packages，未改环境。解释器补丁版本与登记不同，真实数据一致性未验证。

## 下一步从哪接

Docker Claude 先读本文件、README.md、checks/ 下证据，并核对 SHA256SUMS。审阅独立实现和初始 Git 状态查询过宽的记录；不读取真实分数来指导修改。待 M13 被试 12 补跑结束、内存独占解除并另派第二阶段后，才允许按 README 启动真实会话。

精确置换参照宽度未提供；不读禁读 wcal 结果，不据范围猜值。第二阶段派单方提供授权输入或另派独立校准；未提供时聚合中的该诊断明确标未评估。第一阶段无实现阻塞、没有需要用户当场裁定的科研结论。未经正式比对，不声称两实现数值一致；不提交 Git。
