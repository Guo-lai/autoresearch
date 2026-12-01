"""升档、冻结、首次计分与核收的检查（简化骨架，不能直接运行）。"""
from dataclasses import dataclass, field

TIERS = ("paper_screen", "development", "formal")   # 纸面筛查 → 小样本开发 → 正式研究
MAX_PARALLEL_FORMAL = 2
# 这四类节点都要两家厂商各自独立审过，执行该工单的一方不算
TWO_REVIEW_CHECKPOINTS = ("promote", "freeze", "first_real_scoring", "major_conclusion")


@dataclass
class Checkpoint:
    kind: str                     # TWO_REVIEW_CHECKPOINTS 之一
    executor_vendor: str
    reviews: list = field(default_factory=list)   # [(vendor, verdict, receipt_id), ...]


def independent_passes(c: Checkpoint) -> set:
    return {v for v, verdict, receipt in c.reviews
            if verdict == "pass" and receipt and v != c.executor_vendor}


@dataclass
class Promotion:
    budget_cap: str           # 这一档的投入上限
    why_worth_it: str         # 假设全部成立，能改变哪条结论或哪个 BCI 分析决定
    prediction: str           # 事先写下的预测
    would_change_my_mind: str # 看到什么观测就承认看走眼


def may_promote(p: Promotion, review: Checkpoint, formal_running: int, to_tier: str) -> list[str]:
    problems = [f"missing {n}" for n in ("budget_cap", "why_worth_it", "prediction", "would_change_my_mind")
                if not getattr(p, n).strip()]
    if len(independent_passes(review)) < 2:
        problems.append("needs two independent reviews from different vendors")
    if to_tier == "formal" and formal_running >= MAX_PARALLEL_FORMAL:
        problems.append("two formal studies already running")
    return problems


def may_score_held_out(study, review: Checkpoint) -> bool:
    """首次用留出数据真实计分：已冻结、单独授权、两家独立审过。"""
    return (study.frozen and study.held_out_authorized
            and review.kind == "first_real_scoring" and len(independent_passes(review)) >= 2)


def reconcile(ticket, ledger) -> str:
    """中断后核收：产物和审查回执都要对得上原工单号和原输入版本。"""
    record = ledger.find(ticket.id, ticket.input_version)
    if (record and record.artifacts_match_expected()
            and record.review_receipt_for(ticket.id, ticket.input_version)):
        return "accepted"
    return "unknown"          # 查不清就保留为未知，不因会话失联而重派


def change_criterion_after_seeing_data(change, ruling, report, deviations, brief):
    """看过数据后改判据：只限可撤回、有科学依据的调整。"""
    if not (change.reversible and change.scientific_basis):
        raise PermissionError("not allowed after seeing data")
    if ruling.vendor == change.proposer_vendor or not ruling.approved:
        raise PermissionError("needs an approving ruling from another vendor")
    report.add(result_under_original_criterion=change.original_result)   # 原判据结果照报
    deviations.append(change.describe(after_seeing_scores=True, ruling=ruling,
                                      how_to_revert=change.revert_plan))
    brief.pin_to_top(change.summary())
