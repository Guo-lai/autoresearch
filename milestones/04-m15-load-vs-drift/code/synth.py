"""M15 合成对照（登记 4.1，v1.3）：x_t = a·y_t·u + g(t)·v + ε_t，检查实现能否恢复已知行为；
另按第 6 节规则在合成零数据上校准置换判定的 (m0, w)。

用法：
  python synth.py --quick                 只跑极小网格做冒烟，不作为 4.1 的结果
  python synth.py grid  [--workers N]     网格 + 附加情形 + 通过线判定 → synth_results.json
  python synth.py wcal  [--workers N]     置换判定 (m0, w) 校准 → wcal_results.json
  python synth.py supp  [--workers N]     v1.8 补充稳定性运行（只有漂移各格，新种子）→ supp_results.json
通过线写在 check_pass()，冻结前不改。
"""
import argparse
import json
import os
import sys
from multiprocessing import Pool
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import constructions as K  # noqa: E402

D = 30
N_TRIALS = 150
GRID = (0.0, 0.3, 0.6, 1.2)
DRIFTS = ("linear", "piecewise", "walk")
N_SUB = 30
N_MC = 5
N_MC_MAX = 20
MAX_TRIES = 20
TOL_NULL = 0.02
TOL_LOADONLY = 0.02
TOL_MONO = 0.01
N_WCAL = 10
# v1.8 补充稳定性运行（登记 4.1 末段）：只重跑「只有漂移」检查涉及的格，新种子命名空间，M 次，通过线不变
SUPP_TAG = "synth-v18"
SUPP_MC = 100
SUPP_CELLS = ("linear-0.0-0.0",) + tuple(f"{d}-0.0-{b}" for d in ("linear", "piecewise", "walk") for b in (0.3, 0.6, 1.2))
Z99 = 2.576
DATA_004117 = Path(os.environ.get("M15_DS004117", "<DATA_DIR>/openneuro/ds004117"))


def make_session(a, b, drift, rng, n_trials=N_TRIALS, cos_uv=None, k4=False):
    if k4:  # 每段恰 5 L、5 H、5 其他，段内随机序 → k=4（登记 4.1 k=4 验收格）
        cond = np.concatenate([rng.permutation(np.repeat(np.array(["L", "O", "H"]), 5)) for _ in range(K.N_SEG)])
        n_trials = len(cond)
    else:
        cond = rng.permutation(np.repeat(np.array(["L", "O", "H"]), n_trials // 3))
    y = np.where(cond == "H", 1.0, np.where(cond == "L", -1.0, 0.0))
    u = rng.standard_normal(D); u /= np.linalg.norm(u)
    if cos_uv is None:
        v = rng.standard_normal(D); v /= np.linalg.norm(v)
    else:
        w = rng.standard_normal(D); w -= (w @ u) * u; w /= np.linalg.norm(w)
        v = cos_uv * u + np.sqrt(1 - cos_uv ** 2) * w
    t = np.arange(n_trials)
    if drift == "linear":
        g = b * (t / n_trials - 0.5)
    elif drift == "piecewise":
        lv = rng.standard_normal(K.N_SEG) * b
        g = np.concatenate([np.full(len(s), lv[i]) for i, s in enumerate(K.segments(n_trials))])
    else:
        g = np.cumsum(rng.standard_normal(n_trials)) * b / np.sqrt(n_trials)
    X = a * y[:, None] * u + g[:, None] * v + rng.standard_normal((n_trials, D))
    trials = [{"cond": str(c), "usable": True} for c in cond]
    return trials, X


def cells():
    """(名字, drift, a, b, n_trials, cos_uv, 是否设通过线)；n_trials=0 表示 k=4 验收格。"""
    out = []
    for drift in DRIFTS:
        for a in GRID:
            for b in GRID:
                if b == 0 and drift != DRIFTS[0]:
                    continue
                out.append((f"{drift}-{a}-{b}", drift, a, b, N_TRIALS, None, a == 0 or b == 0))
    for a in (0.0, 0.6):
        out.append((f"k4-linear-{a}-0.0", "linear", a, 0.0, 0, None, True))
    for drift in DRIFTS:
        out.append((f"angle60-{drift}-0.6-0.6", drift, 0.6, 0.6, N_TRIALS, 0.5, False))
    for a, b in ((0.0, 0.0), (0.6, 0.0), (0.0, 0.6)):
        out.append((f"n75-linear-{a}-{b}", "linear", a, b, 75, None, False))
    return out


def _one_session(job):
    name, drift, a, b, n_trials, cos_uv, m, s, reps, *rest = job
    tag = rest[0] if rest else "synth"  # 种子命名空间；默认 "synth" 与 v1.7 及以前逐位相同
    for j in range(MAX_TRIES):  # 结构不合格 → 按尝试号确定性补抽（登记 4.1）
        rng = np.random.default_rng(K.seed(tag, name, m, s, j))
        trials, X = make_session(a, b, drift, rng, n_trials or N_TRIALS, cos_uv, k4=(n_trials == 0))
        if K.structure_ok(trials)[0]:
            res = K.session_aucs(trials, X, (tag, f"{name}-{m}", s), reps=reps)
            return name, m, s, res["auc"], j
    raise K.IntegrityError(f"synth {name} m={m} s={s}: {MAX_TRIES} tries all structurally invalid")


def run_grid(cell_list, n_sub, n_mc, reps, workers, tag="synth"):
    jobs = [(c[0], c[1], c[2], c[3], c[4], c[5], m, s, reps, tag)
            for c in cell_list for m in range(n_mc) for s in range(n_sub)]
    with Pool(workers) as p:
        res = p.map(_one_session, jobs, chunksize=4)
    return aggregate(cell_list, res, n_sub, n_mc)


def aggregate(cell_list, res, n_sub, n_mc):
    """res: [(格名, m, s, auc 字典, 拒绝次数)] → 每格：m 内被试均值 Q_m、格均值、SE = sd(Q_m)/√M、拒绝率。"""
    out = []
    for c in cell_list:
        mc = []
        for m in range(n_mc):
            subs = [r[3] for r in res if r[0] == c[0] and r[1] == m]
            if len(subs) != n_sub:
                raise K.IntegrityError(f"{c[0]} m={m}: {len(subs)}/{n_sub} sessions")
            mc.append({k: float(np.mean([x[k] for x in subs])) for k in subs[0]})
        keys = mc[0].keys()
        tries = [r[4] for r in res if r[0] == c[0]]
        out.append({"cell": c[0], "drift": c[1], "a": c[2], "b": c[3], "n_trials": c[4], "cos_uv": c[5],
                    "has_pass_rule": c[6], "n_sessions": len(tries),
                    "reject_rate": float(sum(tries) / (sum(tries) + len(tries))),
                    "n_mc": n_mc, "mc": mc,
                    "mean": {k: float(np.mean([x[k] for x in mc])) for k in keys},
                    "se": {k: float(np.std([x[k] for x in mc], ddof=1) / np.sqrt(n_mc)) if n_mc > 1 else None
                           for k in keys}})
    return out


def check_pass(res, only_drift=False):
    """登记 4.1 通过线 + 稳定性自查。返回 {检查名: {ok, stable, ...}}。
    only_drift=True：只算「只有漂移」一节，另加零格 B、C、T 两种 CV 的水平检查 supp-null-*（v1.8 补充运行用，
    agy <run-id> 建议：新种子下单调起点本身也须在 0.5 ± 0.02）。"""
    from scipy.stats import t as tdist
    by = {r["cell"]: r for r in res}
    chk = {}

    def level(name, cell, key, target, tol):
        r = by[cell]
        chk[name] = {"ok": abs(r["mean"][key] - target) <= tol, "value": r["mean"][key],
                     "stable": r["se"][key] <= tol / 3}

    def absbelow(name, cell, key, tol):
        r = by[cell]
        chk[name] = {"ok": abs(r["mean"][key]) < tol, "value": r["mean"][key], "stable": r["se"][key] <= tol / 3}

    def nondecreasing(name, cells, key):
        diffs, ses = [], []
        for c0, c1 in zip(cells, cells[1:]):
            diffs.append(by[c1]["mean"][key] - by[c0]["mean"][key])
            ses.append(float(np.hypot(by[c0]["se"][key], by[c1]["se"][key])))
        chk[name] = {"ok": all(d >= -TOL_MONO for d in diffs), "diffs": diffs,
                     "stable": all(x <= TOL_MONO / 3 for x in ses)}

    def covers0(name, cell, key):
        r = by[cell]
        vals = np.array([m[key] for m in r["mc"]])
        half = tdist.ppf(0.975, len(vals) - 1) * r["se"][key]
        lo, hi = vals.mean() - half, vals.mean() + half
        chk[name] = {"ok": bool(lo <= 0 <= hi), "ci": [lo, hi], "stable": r["se"][key] <= TOL_NULL / 3}

    for null_cell, tag in (() if only_drift else (("linear-0.0-0.0", "null"), ("k4-linear-0.0-0.0", "k4null"))):
        for c in ("B", "C", "T"):
            for v in K.CVS:
                level(f"{tag}-{c}|{v}", null_cell, f"{c}|{v}", 0.5, TOL_NULL)
        for v in K.CVS:
            covers0(f"{tag}-delta|{v}-covers0", null_cell, f"delta|{v}")
    if only_drift:
        for c in ("B", "C", "T"):
            for v in K.CVS:
                level(f"supp-null-{c}|{v}", "linear-0.0-0.0", f"{c}|{v}", 0.5, TOL_NULL)
    for v in (() if only_drift else K.CVS):
        for a in GRID[1:]:
            absbelow(f"loadonly-a{a}-delta|{v}", f"linear-{a}-0.0", f"delta|{v}", TOL_LOADONLY)
        absbelow(f"k4load-a0.6-delta|{v}", "k4-linear-0.6-0.0", f"delta|{v}", TOL_LOADONLY)
        nondecreasing(f"loadonly-C|{v}-mono", [f"linear-{a}-0.0" for a in GRID], f"C|{v}")
    for drift in DRIFTS:
        bcells = ["linear-0.0-0.0"] + [f"{drift}-0.0-{b}" for b in GRID[1:]]
        for b in GRID[1:]:
            for v in K.CVS:
                level(f"driftonly-{drift}-b{b}-C|{v}", f"{drift}-0.0-{b}", f"C|{v}", 0.5, TOL_NULL)
        for c in ("T", "B"):
            nondecreasing(f"driftonly-{drift}-{c}|shuffled-mono", bcells, f"{c}|shuffled")
    return chk


def grid_with_escalation(workers, run=None):
    """先 N_MC 次；任一检查不稳定 → 全部格 N_MC_MAX 次重跑（同种子，前 N_MC 次复现）；仍不稳定 → 未定。"""
    run = run or run_grid
    res = run(cells(), N_SUB, N_MC, K.R_REPS, workers)
    chk = check_pass(res)
    if not all(c["stable"] for c in chk.values()):
        res = run(cells(), N_SUB, N_MC_MAX, K.R_REPS, workers)
        chk = check_pass(res)
    if not all(c["stable"] for c in chk.values()):
        verdict = "undetermined"
    else:
        verdict = "pass" if all(c["ok"] for c in chk.values()) else "fail"
    return {"cells": res, "checks": chk, "verdict": verdict, "n_mc": res[0]["n_mc"]}


def supp_run(workers, run=None):
    """v1.8 补充稳定性运行：SUPP_CELLS × SUPP_MC 次 × N_SUB，种子命名空间 SUPP_TAG；只判「只有漂移」一节，
    不加跑：全部稳定且通过 → pass；有不通过 → fail；有不稳定 → undetermined（按未通过处理）。"""
    run = run or run_grid
    cl = [c for c in cells() if c[0] in SUPP_CELLS]
    if len(cl) != len(SUPP_CELLS):
        raise K.IntegrityError("supp cell list mismatch")
    res = run(cl, N_SUB, SUPP_MC, K.R_REPS, workers, tag=SUPP_TAG)
    chk = check_pass(res, only_drift=True)
    if not all(c["stable"] for c in chk.values()):
        verdict = "undetermined"
    else:
        verdict = "pass" if all(c["ok"] for c in chk.values()) else "fail"
    return {"cells": res, "checks": chk, "verdict": verdict, "n_mc": res[0]["n_mc"], "tag": SUPP_TAG}


def final_verdict(grid_out, supp_out):
    """v1.8 合成验收最终判定（登记 4.1）：20 次运行里「只有漂移」以外的检查全部通过且稳定，
    且补充运行的全部检查通过且稳定 → pass；补充运行有不通过 → fail；有不稳定 → undetermined（按未通过处理）。
    20 次运行里非漂移检查本身不过 → fail / undetermined 同理。"""
    if grid_out.get("n_mc") != N_MC_MAX or supp_out.get("n_mc") != SUPP_MC or supp_out.get("tag") != SUPP_TAG:
        raise K.IntegrityError("final_verdict: unexpected run identity")
    expect_supp = set(check_pass([r for r in grid_out["cells"] if r["cell"] in SUPP_CELLS], only_drift=True))
    if set(supp_out["checks"]) != expect_supp:
        raise K.IntegrityError("final_verdict: supp checks do not match the drift-only section")
    rest = [c for n, c in grid_out["checks"].items() if not n.startswith("driftonly-")]
    if len(rest) != len(grid_out["checks"]) - sum(1 for n in expect_supp if n.startswith("driftonly-")):
        raise K.IntegrityError("final_verdict: grid check set mismatch")
    allc = rest + list(supp_out["checks"].values())
    if not all(c["ok"] for c in allc):
        return "fail"
    return "pass" if all(c["stable"] for c in allc) else "undetermined"


# ---------- 置换判定 (m0, w) 校准（登记 4.1 末条、第 6 节） ----------
def _structure_003523():
    subs = json.load(open(HERE / "SUBJECT_LISTS.json"))["ds003523"]["confirm"]
    sys.path.insert(0, str(HERE))
    import features as F  # 只用事件表解析，不读 EEG
    cache = HERE / "admission" / "cache"
    out = {}
    for sub in subs:
        sess = {}
        for ses in ("ses-01", "ses-02", "ses-03"):
            hits = sorted(cache.glob(f"ds003523__{sub}__{ses}__eeg__*_events.tsv"))
            if len(hits) != 1:
                raise FileNotFoundError(f"{sub} {ses}: {len(hits)} cached events files")
            sess[ses] = [{"cond": e["cond"], "usable": (not e["bad"]) and e["cond"] in ("L", "H")}
                         for e in F.events_003523(hits[0])]
        out[sub] = (sess, 63 * 3)  # 63 头皮导（prerun.picks_003523）
    return out


def _structure_004117():
    subs = json.load(open(HERE / "SUBJECT_LISTS.json"))["ds004117"]["confirm"]
    import csv
    import features as F
    out = {}
    for sub in subs:
        eeg = DATA_004117 / sub / "ses-01" / "eeg"
        evs = sorted(eeg.glob(f"{sub}_ses-01_task-WorkingMemory_run-*_events.tsv"),
                     key=lambda p: int(p.name.split("run-")[1].split("_")[0]))
        if not evs:
            raise FileNotFoundError(f"{sub}: no events")
        trials = []
        for p in evs:
            trials += [{"cond": e["cond"], "usable": (not e["bad"]) and e["cond"] in ("L", "H")}
                       for e in F.events_004117(p)]
        ch = sorted(eeg.glob(f"{sub}_ses-01_task-WorkingMemory_run-*_channels.tsv"))
        n_ch = {sum(1 for r in csv.DictReader(open(c), delimiter="\t") if r["type"].upper() == "EEG") for c in ch}
        if len(n_ch) != 1:
            raise ValueError(f"{sub}: EEG channel count differs across runs {n_ch}")
        out[sub] = ({"ses-01": trials}, 3 * n_ch.pop())
    return out


def _one_wcal(job):
    ds, sub, ses, trials, dim, m = job
    rng = np.random.default_rng(K.seed(ds, sub, ses, "wcal", m))
    X = rng.standard_normal((len(trials), dim))
    res = K.session_perm(trials, X, (ds, sub, ses))
    return ds, sub, ses, m, res


def wcal_jobs(structs):
    """structs: {数据集: {被试: ({会话: 试次表}, 维数)}}。沿用主分析资格：ds003523 三会话须全部结构合格，
    否则整人排除；ds004117 单会话。结构准入只按事件表（不含截窗越界，属近似）。"""
    jobs, excluded = [], []
    for ds, struct in structs.items():
        for sub, (sess, dim) in struct.items():
            oks = {ses: K.structure_ok(t)[0] for ses, t in sess.items()}
            if ds == "ds003523" and (len(sess) != 3 or not all(oks.values())):
                excluded.append([ds, sub, "not all 3 sessions structurally ok"])
                continue
            for ses, t in sess.items():
                if not oks[ses]:
                    excluded.append([ds, sub, ses])
                    continue
                jobs += [(ds, sub, ses, t, dim, m) for m in range(N_WCAL)]
    return jobs, excluded


def wcal_aggregate(rows, n_wcal=N_WCAL):
    """rows: [(数据集, 被试, 会话, m, {构造|CV: 置换均值})] → 每个数据集 × 构造 × CV 的 m0、s、w、SE_m0、诊断标记。"""
    out = {}
    for ds in sorted({r[0] for r in rows}):
        rr = [r for r in rows if r[0] == ds]
        subs = sorted({r[1] for r in rr})
        n_ses = len({(r[1], r[2]) for r in rr})
        for key in sorted(rr[0][4]):
            sub_mean, sub_var = [], []
            for sub in subs:
                sess = sorted({r[2] for r in rr if r[1] == sub})
                means, vars_ = [], []
                for ses in sess:
                    vals = np.array([r[4][key] for r in rr if r[1] == sub and r[2] == ses])
                    if len(vals) != n_wcal or not np.all(np.isfinite(vals)):
                        raise K.IntegrityError(f"wcal incomplete {ds} {sub} {ses} {key}")
                    means.append(vals.mean()); vars_.append(vals.var(ddof=1))
                sub_mean.append(np.mean(means)); sub_var.append(np.sum(vars_) / len(sess) ** 2)
            sdev = float(np.sqrt(np.sum(sub_var)) / len(subs))
            m0 = float(np.mean(sub_mean))
            se_m0 = sdev / np.sqrt(n_wcal)
            out.setdefault(ds, {})[key] = {
                "m0": m0, "s": sdev, "w": float(Z99 * sdev), "se_m0": float(se_m0),
                "m0_flag": bool(abs(m0 - 0.5) > 3 * se_m0), "n_subjects": len(subs), "n_sessions": n_ses}
    return out


def run_wcal(workers):
    jobs, excluded = wcal_jobs({"ds003523": _structure_003523(), "ds004117": _structure_004117()})
    with Pool(workers) as p:
        res = p.map(_one_wcal, jobs, chunksize=2)
    return {"n_wcal": N_WCAL, "excluded": excluded, "datasets": wcal_aggregate(res)}


def run_meta(args):
    import hashlib
    import platform
    import scipy
    import sklearn
    h = {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in ("synth.py", "constructions.py", "features.py")}
    return {"argv": sys.argv, "workers": args.workers, "python": platform.python_version(), "numpy": np.__version__,
            "scipy": scipy.__version__, "sklearn": sklearn.__version__, "sha256": h,
            "params": {"N_SUB": N_SUB, "N_MC": N_MC, "N_MC_MAX": N_MC_MAX, "R": K.R_REPS, "N_WCAL": N_WCAL,
                       "SUPP_MC": SUPP_MC, "SUPP_TAG": SUPP_TAG}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", choices=("grid", "wcal", "supp"))
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--workers", type=int, default=1)
    args = ap.parse_args()
    if args.quick:
        cl = [c for c in cells() if c[0] in ("linear-0.0-0.0", "linear-1.2-0.0", "angle60-linear-0.6-0.6",
                                               "n75-linear-0.0-0.0", "k4-linear-0.0-0.0")]
        res = run_grid(cl, n_sub=3, n_mc=2, reps=2, workers=args.workers)
        for r in res:
            print(r["cell"], r["n_sessions"], round(r["reject_rate"], 3), {k: round(v, 3) for k, v in r["mean"].items()})
    elif args.mode == "grid":
        json.dump({**grid_with_escalation(args.workers), "meta": run_meta(args)},
                  open(HERE / "synth_results.json", "w"), indent=1)
    elif args.mode == "supp":
        out = supp_run(args.workers)
        out["final_verdict"] = final_verdict(json.load(open(HERE / "synth_results.json")), out)
        json.dump({**out, "meta": run_meta(args)}, open(HERE / "supp_results.json", "w"), indent=1)
        print("supp verdict", out["verdict"], "final", out["final_verdict"])
    elif args.mode == "wcal":
        json.dump({**run_wcal(args.workers), "meta": run_meta(args)}, open(HERE / "wcal_results.json", "w"), indent=1)
    else:
        ap.error("need --quick or a mode")
