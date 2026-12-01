"""每小时一轮的研究负责人（简化骨架，不能直接运行）。

由系统定时器在每小时 :10 启动。外层程序先查能不能开轮，再起一次模型会话；
会话内读规则、对账、做决定、写记录。
"""
from dataclasses import dataclass

REQUIRED_WINDOWS = ("5h", "7d")   # 官方返回的两个额度窗口，缺一个就当读不到


@dataclass
class StartupSnapshot:
    """开轮前由受保护的读取程序生成，模型会话本身改不了。"""
    paused: bool                 # 看板上的暂停开关
    waiting_for_decision: bool   # 有事在等维护者决定
    new_research_permitted: bool # 授权明确允许开新研究
    rules_readable: bool         # 受保护的规则、研究范围读得到
    ledger_readable: bool        # 任务账本读得通
    state_readable: bool         # 研究状态读得通
    quota_used: dict             # 如 {"5h": 41, "7d": 63}


def stop_line(policy: dict) -> float:
    # 停止线写在模型改不了的配置里：min(配置上限, 100 - 人工保留)
    return min(policy["ceiling"], 100 - policy["human_reserve"])


def may_open_round(s: StartupSnapshot, policy: dict) -> str | None:
    """返回不开轮的理由；可以开轮时返回 None。读不到的项一律按不可开处理。"""
    if s.paused:
        return "paused"
    if s.waiting_for_decision:
        return "waiting for maintainer"
    if not (s.new_research_permitted and s.rules_readable):
        return "not authorized"
    if not (s.ledger_readable and s.state_readable):
        return "ledger or state unreadable"
    if any(w not in s.quota_used for w in REQUIRED_WINDOWS):
        return "quota unreadable"
    if any(s.quota_used[w] >= stop_line(policy) for w in REQUIRED_WINDOWS):
        return "quota stop line"
    return None


def may_dispatch(read_quota, policy: dict, opened_at_used: dict) -> bool:
    """轮内派单前：开轮时额度已偏高，就每单重读一次。"""
    if max(opened_at_used.values()) < policy["recheck_from"]:
        return True
    now = read_quota()
    return all(w in now and now[w] < stop_line(policy) for w in REQUIRED_WINDOWS)


LEAD_STEPS = [
    "链路体检：协调进程、工人、队列是否健康",
    "读目标、规则、上一轮交接和现行决定（记下修订号）",
    "对账：状态不明的旧工单按原编号查产物；查不清标 unknown，不重派",
    "决定：哪个观测最值得花下一笔算力；写明它影响哪条已发表结论、两种解释各预测什么",
    "派工交给协调员（每单先过 may_dispatch）；升档、冻结走 gates.py 的检查",
    "收尾：预测、实测、缺口、下一步写入项目记录；空轮如实记为空轮",
]


def run_round(snapshot: StartupSnapshot, policy: dict, start_session) -> str:
    reason = may_open_round(snapshot, policy)
    if reason:
        return f"skip: {reason}"           # 只写一行日志就退出
    prompt = "\n".join(LEAD_STEPS)
    return start_session(prompt, timeout=policy["round_timeout_seconds"])
