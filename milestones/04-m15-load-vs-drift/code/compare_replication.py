"""M15 登记第 10 节：正式方 vs 盲复现（replications/m15-codex/out）比对。揭盲后写（11-11），判据原文照登记：
每个被试、每个 CV 的 Δ 绝对差 ≤ 0.01 的比例 ≥ 90%，且最大绝对差 ≤ 0.03；同时核对试次 ID、k、折分配。

可比范围（写在看比对结果之前）：
- Δ 判据：ds004117 确认集主分析被试（两边都完成的会话）× 两种 CV。正式方开发集只存结构字段（prerun_report.json
  无 AUC），开发集 Δ 不可比，如实记「未比」。去 run 敏感性两例单列，不进判据比例。
- k / 可用试次 / 每段 L、H 计数：确认集全部会话 + 开发集（prerun_report.json）。
- 试次选择：正式方每次重复的平衡诊断（idx 均值、各 run 入选数、rel_pos、前一试次比例、run_edge）与复现方同名量逐项相等。
- 折分配：用正式方 constructions.folds 与正式方种子，按复现方的标签与段号重算 4 折，与复现方 fold_assignment 及
  留区组对两折逐一相等（复现方标签/段号先与正式方 draw 的输出核对，见 selection 一项）。
用法：runner/venvs/eeg/bin/python compare_replication.py <输出 json>
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import constructions as C  # noqa: E402

REP = HERE.parent / "replications" / "m15-codex" / "out"
FORMAL = HERE / "formal_v110"
TOL, FRAC, MAXD = 0.01, 0.90, 0.03
EPS = 1e-9


def jl(p):
    return json.loads(Path(p).read_text())


def selection_check(f, r):
    """正式方 balance（每构造 20 次重复）与复现方 repetitions[*][c]['balance'] 逐项比。返回不一致条目列表。"""
    bad = []
    for c in C.CONSTRUCTIONS:
        fb = f["balance"][c]
        for i, fr in enumerate(fb):
            rb = r["repetitions"][i][c]["balance"]
            n = len(r["repetitions"][i][c]["indices"])
            pairs = [("idx", fr["idx"], rb["original_index_mean"]),
                     ("run_edge", fr["run_edge"], rb["run_boundary_distance"]),
                     ("rel_pos", fr["rel_pos"], float(np.mean(rb["segment_relative_position"]))
                      if isinstance(rb["segment_relative_position"], list) else rb["segment_relative_position"]),
                     ("prev_L", fr["prev_L"], rb["previous"]["L"]), ("prev_H", fr["prev_H"], rb["previous"]["H"]),
                     ("prev_O", fr["prev_O"], rb["previous"]["other"]), ("prev_none", fr["prev_none"], rb["previous"]["none"])]
            for name, a, b in pairs:
                if abs(a - b) > EPS:
                    bad.append([c, i, name])
            fr_runs = {k: v for k, v in fr["runs"].items()}
            rr_runs = {k: round(v * n) for k, v in rb["run_proportion"].items()}
            if {k: v for k, v in fr_runs.items() if v} != {k: v for k, v in rr_runs.items() if v}:
                bad.append([c, i, "runs"])
    return bad


def fold_check(key3, r):
    """用正式方 folds()+种子重算，与复现方逐重复、逐构造比。"""
    bad = []
    for i, rep in enumerate(r["repetitions"]):
        for c in C.CONSTRUCTIONS:
            y = np.array(rep[c]["labels"])
            seg = np.array(rep[c]["segments"])
            rs = C.seed(*key3, i, c, "cv") % 2**31
            for v in C.CVS:
                ff = C.folds(v, y, seg, rs)
                rf = rep[c]["cv"][v]["folds"]
                # 折作为（训练集, 测试集）对的集合比较，不比折的先后：折内 AUC 等权平均与次序无关。
                # 这一点是首跑看到留区组对两折次序相反（复现方先以前半区为测试）后补的，见 JOURNAL 11-11。
                fs = {(tuple(sorted(map(int, tr))), tuple(sorted(map(int, te)))) for tr, te in ff}
                rset = {(tuple(sorted(x["train"])), tuple(sorted(x["test"]))) for x in rf}
                same = len(ff) == len(rf) == len(fs) and fs == rset
                if not same:
                    bad.append([c, i, v])
    return bad


def struct_check(f, r):
    out = []
    if f.get("k") != r["structure"].get("k"):
        out.append("k")
    if f.get("per_segment_LH") is not None and f["per_segment_LH"] != r["structure"]["counts"]:
        out.append("per_segment_LH")
    return out


def main(out_path):
    res = {"criteria": {"tol": TOL, "frac": FRAC, "max": MAXD}, "ds004117_confirm": {}, "sensitivity_drop_run": {},
           "dev_structure": {}, "not_compared": []}
    lists = jl(HERE / "SUBJECT_LISTS.json")
    diffs, rows = [], []
    for s in lists["ds004117"]["confirm"]:
        f = jl(FORMAL / "ds004117" / f"{s}_ses-01.json")
        r = jl(REP / "ds004117" / f"{s}_ses-01.json")
        key3 = ("ds004117", s, "ses-01")
        row = {"formal_status": f["status"], "rep_status": r["status"], "struct_mismatch": struct_check(f, r)}
        if f["status"] == "done" and r["status"] == "complete":
            for v in C.CVS:
                d = abs(f["auc"][f"delta|{v}"] - r["delta"][v])
                row[f"absdiff|{v}"] = d
                diffs.append(d)
            row["selection_mismatch"] = selection_check(f, r)
            row["fold_mismatch"] = fold_check(key3, r)
        res["ds004117_confirm"][s] = row
    n = len(diffs)
    frac = sum(d <= TOL for d in diffs) / n if n else None
    ok_struct = all(not v["struct_mismatch"] and not v.get("selection_mismatch") and not v.get("fold_mismatch")
                    for v in res["ds004117_confirm"].values())
    status_same = all((v["formal_status"] == "done") == (v["rep_status"] == "complete")
                      for v in res["ds004117_confirm"].values())
    res["summary"] = {"n_pairs": n, "frac_within_tol": frac, "max_absdiff": max(diffs) if diffs else None,
                      "delta_criterion_met": bool(n and frac >= FRAC and max(diffs) <= MAXD),
                      "status_agree": status_same, "structure_selection_folds_agree": ok_struct}
    for s, run in (("sub-010", 1), ("sub-022", 4)):
        f = jl(FORMAL / "ds004117" / f"{s}_ses-01_drop-run-{run}.json")
        r = jl(REP / "ds004117" / f"{s}_ses-01.drop-run-{run}.json")
        res["sensitivity_drop_run"][f"{s}-drop{run}"] = {
            **{f"absdiff|{v}": abs(f["auc"][f"delta|{v}"] - r["delta"][v]) for v in C.CVS},
            "struct_mismatch": struct_check(f, r), "selection_mismatch": selection_check(f, r),
            "fold_mismatch": fold_check(("ds004117", s, "ses-01"), r) if False else "not_checked_drop_key"}
    pr = {(x["dataset"], x["subject"], x["session"]): x for x in jl(HERE / "prerun_report.json")["sessions"]}
    for (ds, s, ses), x in sorted(pr.items()):
        p = REP / ds / f"{s}_{ses}.json"
        if not p.exists():
            res["dev_structure"][f"{ds}/{s}/{ses}"] = "rep_missing"
            continue
        r = jl(p)
        res["dev_structure"][f"{ds}/{s}/{ses}"] = struct_check(x, r) + (
            ["n_usable"] if [x["n_usable"]["L"], x["n_usable"]["H"]] != r["structure"]["totals"] else [])
    res["not_compared"] = ["开发集 Δ：正式方 prerun_report.json 不存 AUC",
                           "去 run 两例的折分配：正式方去 run 会话的种子键未在本脚本核实"]
    Path(out_path).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps(res["summary"], ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1])
