2026-11-10 01:15 UTC+8 | 执行模型：Windows Codex（GPT-6）

# Modal 实测环境

续跑实际镜像：`im-NtISSYD7ESYE5dKdLCrAfS`；Python：`3.12.10 (main, May 21 2025, 23:34:56) [GCC 12.2.0]`；架构：`x86_64`。
CPU 型号：`unknown`（若为 unknown，表示未查到，未推断型号）。
Modal Function；cpu=1；申请内存 12288 MiB（12 GiB）；timeout=10800 秒；续跑最大分析并发 20；上一轮最大并发 10。

| 包 | 任务给定本机版本 | 云端实测版本 | 对照 |
|---|---|---|---|
| mne | 1.13.2 | 1.13.2 | 一致 |
| moabb | 1.7.2 | 1.7.2 | 一致 |
| scikit-learn | 1.9.1 | 1.9.1 | 一致 |
| pyriemann | 0.12 | 0.12 | 一致 |
| numpy | 2.5.4 | 2.5.4 | 一致 |
| scipy | 1.18.1 | 1.18.1 | 一致 |

环境变量：MNE_DATA=<DATA_DIR>/mne_data, MOABB_DOWNLOAD_PROVIDER=upstream, HF_HUB_OFFLINE=1, PYTHONDONTWRITEBYTECODE=1, OMP_NUM_THREADS=1, OPENBLAS_NUM_THREADS=1, MKL_NUM_THREADS=1, MNE_DONTWRITE_HOME=true
REP_WORK=/rep/work。确认分析设置 block_network=True，下载为独立 Function。未在本机下载或分析，未附加 Modal Secret。
“本机版本”依据任务给定清单；未为复核版本进入 ar-runner。续跑环境实测、原环境实测和冻结哈希均保留。
来源：`<PROJECT_ROOT>/replications/m13-codex/logs-confirm/modal-rest/resume-environment.json:1`；`<PROJECT_ROOT>/replications/m13-codex/logs-confirm/modal-rest/environment.json:1`；`<PROJECT_ROOT>/replications/m13-codex/modal/modal_rep.py:1`。
CPU/内存计费取申请值与实用量中较高者：[Modal 官方资源说明](https://modal.com/docs/guide/resources)。
