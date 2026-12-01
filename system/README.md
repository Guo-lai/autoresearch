# system/：代码骨架

[回运行说明](../docs/how-it-runs.zh-CN.md)

这里的代码是**简化骨架，不能直接运行**，用来说明系统的几个主要环节各自做什么。生产代码约 7,700 行 Python，跑在私有环境里。这是 12 月 1 日的统计，范围包括引擎控制、协调通道和看门程序，不含测试和研究脚本。它和我的账号、机器、看板绑在一起，所以不公开。

| 骨架文件 | 对应的生产组件（行数） | 做什么 |
|---|---|---|
| [hourly_round.py](hourly_round.py) | `engine.py`（419）、`startup_reader.py`、`quota_recheck.py`、`codex_quota.py`（210） | 每小时一轮：先查暂停、额度和授权，再起一次研究负责人会话 |
| [lane_daemon.py](lane_daemon.py) | `lane-daemon.py`（259）、`coordinator_failover.py`（577）、`agent_slots.py`、`model_roles.py`（213） | 常驻协调：补满工人位置；有事件时叫醒协调轮；协调员失联时由另一家接手 |
| [gates.py](gates.py) | `review_task.py`（616）、`task_ledger.py`（533）、`reconcile_round.py`（276） | 升档、冻结、首次计分前的检查，跨厂商独立审查，以及中断后按原工单核收 |
| [host_worker.py](host_worker.py) | `fleet_submit.py`、`worker.py`、主机侧桥接（约 900） | 主机主动去看板队列领计算任务、交回执；云端连不进主机 |

另有两部分生产组件没有写骨架：看门程序 `judge.py`（155 行，负责心跳、失联告警和第二意见），以及链路体检和简报工具 `lane_health.py`、`coord_brief.py`（共约 800 行）。

其他内容（规则文件、提示词、任务账本、研究记录）都是普通的 Markdown 和 JSON。它们的作用，见[运行说明](../docs/how-it-runs.zh-CN.md)。

---

**English.** These are **simplified skeletons that do not run**. They show what each main part of the system does. The production code is about 7,700 lines of Python running in a private environment (counted on 1 December: engine control, coordination channel and watch; tests and study scripts excluded). It is tied to my accounts, machines and project board, so it is not published. The table above maps each skeleton to its production components; line counts are in parentheses. Code comments are in Chinese. See [How it runs](../docs/how-it-runs.md) for the full explanation.
