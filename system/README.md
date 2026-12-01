# system/：代码骨架

[运行方式](../docs/how-it-runs.zh-CN.md)

简化骨架，不能运行。生产代码约 7,700 行 Python（12 月 1 日统计，含引擎控制、协调通道、看门程序，不含测试和研究脚本）。

| 骨架 | 对应的生产组件（行数） | 作用 |
|---|---|---|
| [hourly_round.py](hourly_round.py) | `engine.py`（419）、`startup_reader.py`、`quota_recheck.py`、`codex_quota.py`（210） | 开轮前检查暂停、额度和授权，然后启动研究负责人会话 |
| [lane_daemon.py](lane_daemon.py) | `lane-daemon.py`（259）、`coordinator_failover.py`（577）、`agent_slots.py`、`model_roles.py`（213） | 补满工人位，按事件唤醒协调轮，协调员失联时切换到另一家模型 |
| [gates.py](gates.py) | `review_task.py`（616）、`task_ledger.py`（533）、`reconcile_round.py`（276） | 升档、冻结、首次计分前的检查，跨厂商独审，按原工单核收 |
| [host_worker.py](host_worker.py) | `fleet_submit.py`、`worker.py`、本地桥接（约 900） | 工作站从看板队列领取计算任务、交回执 |

未写骨架的部分：看门程序 `judge.py`（155 行）；链路体检和简报工具 `lane_health.py`、`coord_brief.py`（约 800 行）。规则、提示词、任务账本、研究记录都是 Markdown 和 JSON 文件。

---

**English.** Simplified skeletons; they do not run. Production code is about 7,700 lines of Python (counted 1 December: engine control, coordination channel and watch; tests and study scripts excluded). The table maps each skeleton to its production components, with line counts in parentheses. Code comments are in Chinese. See [How it runs](../docs/how-it-runs.md).
