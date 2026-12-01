# M15 stage 2 重跑交接

状态：DONE
最后更新时间（UTC）：2026-11-11T02:24:26.694571+00:00
派遣：<run-id>

## 已完成的步骤
1. 读取前单PROGRESS、README第二阶段记录和Windows报告，核对旧任务已结束。
2. 先添加反例复现序列化错误，只修改write_json；新增两项测试、14项会话测试、完整合成写出和汇总自测通过。
3. 保留旧out/至out_attempt1/并核对全部原字节；32对象各新增一次、全部记第2次，状态done 31、excluded 1、failed 0。
4. 五份汇总生成，完成身份/哈希/完整性验证与Windows报告，交付校验清单。

## 已完成/未完成对象
未尝试对象：无。仍failed对象：无。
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


## 产物路径与sha256
根目录：<PROJECT_ROOT>/replications/m15-codex
- out/stage2_jobs.json：807f313af652360b9ab10428b8aabb2574398f84b47cc0ec7dc1acaee859dfb5
- out/stage2_controller.json：d0e5d9a5b27aad7de581a1425b459080d95b7fa197ac434274b3ae8953bc92e7
- out/stage2.log：4351283ce997241e7ef9d7e6b24833a225bf91c30ecf1b61c4e52b4dce688bc2
- checks/rerun/verification.json：33db71996bec1917e239b38530c717c1c655ba73a921ca5d70661ade7d220a89
- rep_session.py：2f1e5b9ccff7478f7551d74065bfe45a55e377ac79c4b03103beee6e9cb9bb81
- rep_aggregate.py：327cc6bb2d6ee098de5e3aa4e30aa9c2f4f98c2f8049a3e10cdf44ecbb83146d
全部文件（含旧输出与本交接）逐项哈希见SHA256SUMS；清单不自哈希。

## 外部资源状态
Modal未使用；调用编号/Volume/删除状态不适用；本月Modal花费：未查。无runner。
WSL控制PID：1062813；启动UTC：2026-11-11T02:18:05.732923+00:00；start_ticks：3978006。
命令：/usr/bin/python3.12 replications/m15-codex/run_stage2.py --manifest <PROJECT_ROOT>/replications/m15-codex/metadata_manifest.json --data-parent <DATA_DIR>/openneuro --output-root <PROJECT_ROOT>/replications/m15-codex/out --authorize-real-eeg 
日志：<PROJECT_ROOT>/replications/m15-codex/out/stage2.log
结束UTC：2026-11-11T02:22:48.944010+00:00；同身份进程已不存在，见checks/rerun/process_checks.json。
TMPDIR：/tmp/m15-stage2-<run-id>；数值库单线程，会话串行；不重复提交。

## 下一步从哪接
Docker Claude读README「第二阶段重跑记录（序列化修复）」、checks/rerun/verification.json、out/结果、账本及SHA256SUMS。复核存盘修复范围和交付完整性后由Docker Claude审后提交；正式结果对照仍由Docker Claude负责，本单未揭盲、未作研究判断。
