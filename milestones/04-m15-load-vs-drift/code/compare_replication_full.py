"""M15 第 10 节比对补全（揭盲后写，11-11；回应容器 Codex review-20261111T0315 C 项 FAIL）。
用冻结代码（features / constructions / formal._runs，不改）在本机重读 EEG，补三件 compare_replication.py 没做的事：
1. 开发集 Δ：正式方 prerun_report.json 不存 AUC，这里用冻结的 K.session_aucs 对开发集 9 个会话重算正式方 Δ，
   与复现方逐会话比；被试层 Δ = 该被试已完成会话 Δ 的均值（ds003523 开发被试 1–2 个会话，照 formal.subject_row 的「会话均值」口径）。
2. 试次 ID 逐一核对：每个会话的试次表逐行比（run 号、事件表身份 src_id↔identity、可用标记、条件映射为一一对应），
   每次重复 × 每构造的入选试次序号逐一相等。
3. 折分配：开发集、确认集、去 run 两例全部用正式方种子与 folds() 重算，按（训练集, 测试集）对的集合比较
   （首跑见留区组对两折先后相反后定的比较法，折内 AUC 等权平均与次序无关）。
判据照登记第 10 节原文：Δ 绝对差 ≤ 0.01 的比例 ≥ 90%，最大绝对差 ≤ 0.03（对开发集被试 + ds004117 确认集被试合并计算，
另分开报）。只写 JSON，不打印分数。
用法（runner）：runner/venvs/eeg/bin/python compare_replication_full.py <输出 json>
"""
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import constructions as K  # noqa: E402
import features as F  # noqa: E402
import formal  # noqa: E402

REP = HERE.parent / "replications" / "m15-codex" / "out"
DATA = Path("<DATA_DIR>/openneuro")
TOL, FRAC, MAXD = 0.01, 0.90, 0.03


def jl(p):
    return json.loads(Path(p).read_text())


def trial_table_check(trials, rt):
    bad = []
    if len(trials) != len(rt):
        return [f"n_trials {len(trials)} vs {len(rt)}"]
    cmap, offs = {}, set()
    # 身份编号约定不同（ds003523 正式方 src_id 从 0 起、复现方从 1 起；smoke 测试所见）：要求两者差为全会话同一常数，
    # 另以 onset 逐一相等为锚。
    for i, (t, r) in enumerate(zip(trials, rt)):
        offs.add(int(r["identity"]) - int(t["src_id"]))
        if str(t["run_label"]) != str(r["run"]) or bool(t["usable"]) != bool(r["usable"]) \
                or float(t["onset"]) != float(r["onset"]):
            bad.append(i)
        cmap.setdefault(t["cond"], set()).add(r["condition"])
    if len(offs) != 1:
        bad.append(f"identity offsets {sorted(offs)[:5]}")
    inj = all(len(v) == 1 for v in cmap.values()) and len({next(iter(v)) for v in cmap.values()}) == len(cmap)
    return bad[:20] + ([] if inj else ["cond_map_not_bijective"])


def draw_fold_check(trials, k, key3, rep):
    sel, fold = [], []
    for r in range(K.R_REPS):
        for c in K.CONSTRUCTIONS:
            idx, y, seg = K.draw(trials, k, c, (*key3, r))
            rr = rep["repetitions"][r][c]
            if list(map(int, idx)) != list(rr["indices"]) or list(map(int, y)) != list(rr["labels"]) \
                    or list(map(int, seg)) != list(rr["segments"]):
                sel.append([c, r])
            rs = K.seed(*key3, r, c, "cv") % 2**31
            for v in K.CVS:
                fs = {(tuple(sorted(map(int, a))), tuple(sorted(map(int, b)))) for a, b in K.folds(v, y, seg, rs)}
                rf = rr["cv"][v]["folds"]
                rset = {(tuple(sorted(x["train"])), tuple(sorted(x["test"]))) for x in rf}
                if not (len(rf) == len(fs) and fs == rset):
                    fold.append([c, r, v])
    return sel, fold


def one(ds, sub, ses, drop, rep_path, want_delta):
    rep = jl(rep_path)
    runs = formal._runs(ds, DATA / ds, sub, ses, drop)
    trials, X = F.session_features(runs)
    ok, why, k = K.structure_ok(trials)
    row = {"formal_structure_ok": ok, "formal_k": k, "rep_status": rep["status"], "rep_k": rep["structure"]["k"],
           "trial_table_mismatch": trial_table_check(trials, rep["trials"])}
    if ok and rep["status"] == "complete":
        key3 = (ds, sub, ses)
        row["selection_mismatch"], row["fold_mismatch"] = draw_fold_check(trials, k, key3, rep)
        if want_delta:
            res = K.session_aucs(trials, X, key3, reps=K.R_REPS)
            row["formal_delta"] = {v: res["auc"][f"delta|{v}"] for v in K.CVS}
            row["rep_delta"] = dict(rep["delta"])
    return row


def crit(diffs):
    n = len(diffs)
    return {"n_pairs": n, "frac_within_tol": (sum(d <= TOL for d in diffs) / n) if n else None,
            "max_absdiff": max(diffs) if diffs else None,
            "met": bool(n and sum(d <= TOL for d in diffs) / n >= FRAC and max(diffs) <= MAXD)}


def main(out_path):
    lists = jl(HERE / "SUBJECT_LISTS.json")
    res = {"dev": {}, "confirm_ds004117": {}, "drop_run": {}}
    pr = jl(HERE / "prerun_report.json")["sessions"]
    for x in pr:
        ds, s, ses = x["dataset"], x["subject"], x["session"]
        res["dev"][f"{ds}/{s}/{ses}"] = one(ds, s, ses, None, REP / ds / f"{s}_{ses}.json", True)
    for s in lists["ds004117"]["confirm"]:
        res["confirm_ds004117"][s] = one("ds004117", s, "ses-01", None, REP / "ds004117" / f"{s}_ses-01.json", False)
    for s, d in (("sub-010", 1), ("sub-022", 4)):
        res["drop_run"][f"{s}-drop{d}"] = one("ds004117", s, "ses-01", d,
                                              REP / "ds004117" / f"{s}_ses-01.drop-run-{d}.json", False)
    # 开发集被试层 Δ：已完成会话 Δ 的均值
    subj = {}
    for key, row in res["dev"].items():
        ds, s, _ = key.split("/")
        if "formal_delta" in row:
            subj.setdefault((ds, s), []).append(row)
    dev_diffs = []
    res["dev_subject_delta_absdiff"] = {}
    for (ds, s), rows in sorted(subj.items()):
        for v in K.CVS:
            fm = float(np.mean([r["formal_delta"][v] for r in rows]))
            rm = float(np.mean([r["rep_delta"][v] for r in rows]))
            res["dev_subject_delta_absdiff"][f"{ds}/{s}|{v}"] = abs(fm - rm)
            dev_diffs.append(abs(fm - rm))
    conf = jl(HERE / "results_v110" / "replication_compare.json")["ds004117_confirm"]
    conf_diffs = [v[f"absdiff|{cv}"] for v in conf.values() for cv in K.CVS if f"absdiff|{cv}" in v]
    every = list(res["dev"].values()) + list(res["confirm_ds004117"].values()) + list(res["drop_run"].values())
    res["summary"] = {
        "delta_dev": crit(dev_diffs), "delta_confirm_ds004117": crit(conf_diffs),
        "delta_combined": crit(dev_diffs + conf_diffs),
        "k_agree": all(r["formal_k"] == r["rep_k"] for r in every),
        "status_agree": all(r["formal_structure_ok"] == (r["rep_status"] == "complete") for r in every),
        "trial_tables_agree": all(not r["trial_table_mismatch"] for r in every),
        "selection_agree": all(not r.get("selection_mismatch") for r in every),
        "folds_agree": all(not r.get("fold_mismatch") for r in every),
        "n_sessions_checked": len(every)}
    Path(out_path).write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps({k: v for k, v in res["summary"].items() if not k.startswith("delta")}, ensure_ascii=False))
    print("delta criteria met:", {k: res["summary"][k]["met"] for k in res["summary"] if k.startswith("delta")})


if __name__ == "__main__":
    main(sys.argv[1])
