# M15 stage 2 工程交接

状态：DONE
最后更新时间（UTC）：2026-11-11T01:25:08.157977+00:00
派遣：<run-id>

## 已完成的步骤

1. 阅读第一阶段交接与第二阶段命令；原文保存在 checks/phase1_progress.md。
2. 核对名单及 92 个 run 的既有数据路径；新增 PYTHONPATH 入口保护，完成语法、缺变量与 wait4 验证。
3. WSL 后台串行尝试全部 32 对象，各一次；done 0、excluded 0、failed 32。保留被测代码，不修复确定性错误。
4. 生成五份汇总，输入为空；完成工程记录与逐文件校验清单。

## 对象与未完成项

未尝试对象：无。未修复对象：下表全部 failed；没有真实会话结果可供正式比对。失败均为 JSON 序列化 TypeError，不能当作结构排除，没有可交付 k。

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

## 产物路径与 sha256

根目录：<PROJECT_ROOT>/replications/m15-codex。逐文件 SHA-256 见 SHA256SUMS（含本文件、out/、checks/ 与 Windows 报告，不自哈希）。
- out/stage2_jobs.json：7d620cf78e54bbb2e2e6128e2b0f7199cac60d73911b781dd08396f14bc19fb2
- out/stage2_controller.json：afba1e834890f325d76c09b0bba67d88a1665e18c8fdb6dbd302489335059494
- out/stage2.log：6e3331f18fb4131483799a59a31675e852b95a4190cbcfa2fe99e1b92fdbc4e5
- checks/phaseB_verification.json：3bcec74fa34f4996cdd532795641fa284d04b61aa3dea99188c131eadef594a6
- rep_session.py：94891899469ef803abd11d42f85f757b9ef7140385b4e0db7b62fff1c0d6f4e1
- rep_aggregate.py：327cc6bb2d6ee098de5e3aa4e30aa9c2f4f98c2f8049a3e10cdf44ecbb83146d

## 外部资源状态

Modal 未使用，调用编号与 Volume 及删除状态不适用；本月花费：未查。无 runner 作业。
WSL 后台控制 PID：976439；启动 UTC：2026-11-11T01:16:25.010328+00:00；start_ticks：3607905。
命令：/usr/bin/python3.12 replications/m15-codex/run_stage2.py --manifest <PROJECT_ROOT>/replications/m15-codex/metadata_manifest.json --data-parent <DATA_DIR>/openneuro --output-root <PROJECT_ROOT>/replications/m15-codex/out --authorize-real-eeg 
日志：<PROJECT_ROOT>/replications/m15-codex/out/stage2.log
结束 UTC：2026-11-11T01:20:47.367233+00:00；同身份进程已不存在。提交后立即和运行中再次核验身份，见 checks/phaseB_process_checks.json。
TMPDIR：/tmp/m15-stage2-<run-id>。数据只读、未下载；数值库单线程，会话不并行。

## 下一步从哪接

Docker Claude 读 README 第二阶段记录、账本、对象日志与 SHA256SUMS。先审查真实输入触发的确定性序列化错误；修复与重跑须另派，代码改变后按第一阶段约定在新输出根统一重跑，不复用旧版本结果。本单没有真实会话结果可进入正式比对。参照宽度未提供，诊断 not_evaluated_missing_reference_widths；没有研究判定或机制解释。
