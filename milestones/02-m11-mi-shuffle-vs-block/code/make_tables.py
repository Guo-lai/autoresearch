"""Render stats.json as markdown tables (RESULTS_TABLES.md). Reporting only; no new analysis."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
s = json.loads((HERE / "stats.json").read_text())
P = ("CSP+LDA", "TS+LR")
L = []


def f(x, d=3):
    return "nan" if x is None or x != x else f"{x:+.{d}f}" if abs(x) < 0.5 else f"{x:.{d}f}"


def ci(c):
    return f"[{f(c[0])}, {f(c[1])}]"


L.append("# M11 结果表（由 make_tables.py 从 stats.json 生成）\n")
L.append(f"冻结 audit.py sha256: `{s.get('frozen_audit_sha256')}`\n")
L.append("## 确认性：Lee2019 训练阶段，n=50，Δ = R − K（AUC）\n")
L.append("| 流程 | n | 均值 Δ | SD | 95% BCa | 90% t | p(H) Holm | p(TOST) Holm | p(SUP) Holm | Δ>0 人数 | 结局 |")
L.append("|---|---|---|---|---|---|---|---|---|---|---|")
for p in P:
    r = s["confirmatory"]["tests"][p]
    L.append(f"| {p} | {r['n']} | {f(r['mean'],4)} | {r['sd']:.4f} | {ci(r['ci95_bca'])} | {ci(r['ci90_t'])} | "
             f"{r['p_holm']:.2g} | {r['p_tost_holm']:.2g} | {r['p_sup_holm']:.2g} | {r['n_positive']}/{r['n']} | {r['outcome']} |")


def desc_table(title, d, keys):
    L.append(f"\n## {title}\n")
    L.append("| 量 | " + " | ".join(f"{p} 均值 [95% BCa]" for p in P) + " |")
    L.append("|---|" + "---|" * len(P))
    for k in keys:
        row = []
        for p in P:
            x = d[p][k]
            extra = f" ({x['n_positive']}/{x['n']}>0)" if x.get("n_positive") is not None else ""
            row.append(f"{f(x['mean'])} {ci(x['ci95_bca'])}{extra}")
        L.append(f"| {k} | " + " | ".join(row) + " |")


KEYS = ["d_auc", "d_strat", "d_time", "d_ba", "d_strat_ba", "d_time_ba", "d_fwd", "R", "M", "K", "F",
        "nseg_shuf", "nseg_block", "nperm_shuf", "nperm_block"]
desc_table("Lee2019 描述性（n=50，被试级）", s["lee_descriptive"], KEYS)
for k, v in s["lee_by_session"].items():
    desc_table(f"Lee2019 会话 {k}", v, ["d_auc", "d_strat", "d_time", "R", "M", "K"])
L.append(f"\n探索性被试级 Spearman（N-seg 打乱 AUC vs Δ）：{json.dumps(s['lee_exploratory_spearman_subject_level_nseg_vs_d'])}\n")
for ds, name in (("bnci1", "BNCI2014_001"), ("bnci4", "BNCI2014_004")):
    b = s[ds]
    if b.get("status") != "complete":
        L.append(f"\n## {name}\n\n{b.get('status')}\n"); continue
    desc_table(f"{name}（n=9，描述性，不报 p）", b["descriptive"], KEYS)
    if ds == "bnci4":
        desc_table("BNCI2014_004 无反馈会话 01T/02T", b["no_feedback_sessions_1_2"], ["d_auc", "d_strat", "d_time", "R", "K"])
        desc_table("BNCI2014_004 有反馈会话 03T/04E/05E", b["feedback_sessions_3_5"], ["d_auc", "d_strat", "d_time", "R", "K"])
L.append("\n## 工程标记（Lee 确认性）\n")
L.append("| 流程/臂 | CV 次数 | 折 | 单类预测折 | 未定义折 | 不收敛 | 非有限 |")
L.append("|---|---|---|---|---|---|---|")
for k, g in s["lee_flags"].items():
    L.append(f"| {k} | {g['cv_runs']} | {g['folds']} | {g['single_class_pred_folds']} | {g['undefined_folds']} | {g['convergence_warnings']} | {g['nonfinite']} |")
(HERE / "RESULTS_TABLES.md").write_text("\n".join(L) + "\n", encoding="utf-8")
print("\n".join(L))
