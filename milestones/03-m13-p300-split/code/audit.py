"""M13 审计主程序（草案，未冻结）：一个数据集的一名被试 → 每会话各臂 × 各管线的 AUC。
预处理完全走 MOABB P300 范式（默认 1–24 Hz、数据集默认窗），epoch 起点取自 Epochs.events，
因此 R 臂与 MOABB WithinSessionEvaluation 默认划分同口径。
用法：python audit.py <数据集> <被试> <输出.json> [--engineering]
--null：§7 负对照，标签换成独立 Bernoulli(该会话目标率)，共 N_NULL 次，第 r 次用划分种子 r，只跑 R、C。
--engineering：开发集预跑，只输出工程标记（单类预测、非有限分数、训练集类别计数），不输出 AUC。"""
import json, re, resource, sys
import numpy as np
import mne
import moabb.datasets as D
from moabb.paradigms import P300
from pyriemann.estimation import XdawnCovariances
from pyriemann.tangentspace import TangentSpace
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

import splits

mne.set_log_level("ERROR")
# §3：每个目标选择试次的闪烁数 N 与目标闪烁数（整数恒等）。批 2 的值待 <run-id> 核对后冻结
N_PER_CHAR = {"BNCI2014_008": (120, 20), "BNCI2014_009": (96, 16), "BI2013a": (96, 16),
              "BNCI2015_003": (540, 15), "Huebner2017": (68, 16), "Lee2019_ERP": (60, 10)}
DS_KW = {"BI2013a": dict(non_adaptive=True, adaptive=False, training=True, online=False)}
# 逐会话加载（只为省内存：Lee2019_ERP 一次加载两个会话峰值约 11 GB / 12 GB 机器）。每个会话的 run 各自滤波、截窗，
# 与一次加载全部会话得到的数据相同；会话名仍是 "1"、"2"，会话序号 si 按全体会话排序，负对照种子不变。
PER_SESSION = {"Lee2019_ERP": ("sessions", (1, 2))}
N_NULL = 5
RUN_OFFSET_S = 1e5  # 同一会话不同 run 的时间轴错开，保证跨 run 不判为窗口重叠、字符不跨 run
import os
K, SEEDS = 5, range(int(os.environ.get("M13_SEEDS", "5")))  # M13_SEEDS 只用于本地冒烟


def pipelines(sfreq):
    step = max(1, int(round(sfreq / 32)))
    flat = FunctionTransformer(lambda X: X[:, :, ::step].reshape(len(X), -1))
    return {
        "P1": lambda: make_pipeline(XdawnCovariances(nfilter=4, estimator="lwf", classes=[1]),
                                    TangentSpace(), LogisticRegression(C=1.0, max_iter=1000)),
        "P2": lambda: make_pipeline(flat, StandardScaler(),
                                    LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto")),
    }


def char_ids(onsets_s, y, n, n_t):
    """§3：一个 run 内字符编号 = floor(序号 / n)，并做断言 A–D；返回 (编号, 断言结果字典)。"""
    m = len(onsets_s)
    isi = np.diff(onsets_s)
    thr = max(2.5 * float(np.median(isi)), 1.0) if len(isi) else 1.0  # m<2：无间隔，避免 NaN 写进结果文件
    g = np.arange(m) // n
    nb = m // n
    bounds = np.arange(1, nb) * n  # 第 kn 个闪烁之前的间隔
    ok_a = bool(m > 0 and m % n == 0)
    chk = {
        "A_multiple": ok_a,
        "B_boundary_gaps": bool(ok_a and np.all(isi[bounds - 1] > thr)),
        "C_target_count": bool(ok_a and all(int(y[g == c].sum()) == n_t for c in range(nb))),
        "n_chars": int(nb),
        "boundary_thr_s": float(thr),
    }
    chk["min_boundary_gap_s"] = float(isi[bounds - 1].min()) if ok_a and nb > 1 else None
    return g, chk


def gap_ge_win(chk, win):
    """§3 仅报告的诊断项：最小试次边界间隔是否 ≥ 截窗长度（None = 无边界可比）。"""
    return None if chk["min_boundary_gap_s"] is None else bool(chk["min_boundary_gap_s"] >= win)


MIN_TRAIN_CLASS = 10  # §4：训练集某类 < 10 个则该折不拟合（只会发生在 RG/Rm），该会话从对应次分析排除


def score(clf, X, y, tr, te, engineering, char=None):
    """返回 (合并 AUC, 该折各「测试折 × 试次」格的 AUC 列表, 工程标记)。"""
    tmc = int(np.bincount(y[tr], minlength=2).min())
    if tmc < MIN_TRAIN_CLASS:
        return None, [], {"skipped_small_train": True, "single_class_pred": False, "constant_scores": False,
                          "nonfinite": False, "train_min_class": tmc}
    clf.fit(X[tr], y[tr])
    s = clf.decision_function(X[te])
    flags = {"skipped_small_train": False, "single_class_pred": bool(len(np.unique(s > 0)) < 2), "constant_scores": bool(np.ptp(s) == 0),
             "nonfinite": bool(not np.all(np.isfinite(s))), "train_min_class": tmc}
    if engineering or flags["nonfinite"] or flags["constant_scores"]:  # 非有限或常数分数：不算 AUC，标记交汇总判为作业错误（§5）
        return None, [], flags
    auc = roc_auc_score(y[te], s)
    v = []
    if char is not None:  # 字符内 AUC（次指标）：每个格一个值，由调用方跨折扁平等权平均（§6）
        cs = char[te]
        v = [float(roc_auc_score(y[te][cs == c], s[cs == c])) for c in np.unique(cs) if len(np.unique(y[te][cs == c])) == 2]
    return float(auc), v, flags


def run_arms(P, Xs, ys, g, t, win, engineering, arm_names, seeds):
    arms = {}
    for seed in seeds:
        arms.setdefault("R", []).append(splits.split_R(ys, K, seed))
        arms.setdefault("C", []).append(splits.split_C(ys, g, K, seed))
        if "R3" in arm_names:  # §6 次分析：BNCI2014_009 的 3 折敏感性（R、C 同时改 3 折）
            arms.setdefault("R3", []).append(splits.split_R(ys, 3, seed))
            arms.setdefault("C3", []).append(splits.split_C(ys, g, 3, seed))
        if "RG" in arm_names:
            rg = splits.split_RG(ys, t, win, K, seed)
            arms.setdefault("RG", []).append(rg)
            arms.setdefault("Rm", []).append(splits.split_Rm(ys, rg, K, seed))
    out = {}
    for pn, mk in P.items():
        for an, reps in arms.items():
            aucs, wcs, flags = [], [], []
            for folds in reps:
                for tr, te in folds:
                    a, w, f = score(mk(), Xs, ys, tr, te, engineering, g)
                    aucs.append(a); wcs.extend(w); flags.append(f)
            r = {"n_skipped_small_train": sum(f["skipped_small_train"] for f in flags),
                 "flags_any_single_class": any(f["single_class_pred"] for f in flags),
                 "flags_any_constant_scores": any(f["constant_scores"] for f in flags),
                 "flags_any_nonfinite": any(f["nonfinite"] for f in flags),
                 "train_min_class": min(f["train_min_class"] for f in flags),
                 "train_size_mean": float(np.mean([len(tr) for folds in reps for tr, _ in folds])),
                 "test_chars_mean": float(np.mean([len(np.unique(g[te])) for folds in reps for _, te in folds]))}
            if not engineering:  # 有折被跳过或出现非有限分数 → 该臂在本会话无值（None），由汇总按 §4/§5 处理
                void = r["n_skipped_small_train"] or r["flags_any_nonfinite"] or r["flags_any_constant_scores"]
                r["auc"] = None if void else float(np.mean(aucs))
                r["auc_within_char"] = None if (void or not wcs) else float(np.mean(wcs))
                r["n_within_char_cells"] = len(wcs)
            out[f"{pn}/{an}"] = r
    return out


def null_labels(ys, g, rng, seed):
    """§7 负对照标签：独立 Bernoulli(p)；用实际要跑的划分种子 seed 检查 R、C 每折训练每类 ≥ MIN_TRAIN_CLASS、测试两类都有，否则重抽（最多 100 次）。"""
    p = ys.mean()
    for _ in range(100):
        yn = (rng.random(len(ys)) < p).astype(int)
        if not (K <= yn.sum() <= len(yn) - K):
            continue
        if all(np.bincount(yn[tr], minlength=2).min() >= MIN_TRAIN_CLASS and len(np.unique(yn[te])) == 2
               for sp in (splits.split_R(yn, K, seed), splits.split_C(yn, g, K, seed)) for tr, te in sp):
            return yn
    raise RuntimeError("null labels: could not draw two-class folds")


def run_key(run):
    """run 名按开头的整数排序（"10" 排在 "9" 之后；"0train" < "1test"），无数字的按字符串排在最后。"""
    m = re.search(r"\d+", str(run))
    return (0, int(m.group()), str(run)) if m else (1, 0, str(run))


def loads(name, subj, par):
    """逐次产出 (epochs, labels, meta)：多数数据集一次加载全部会话，PER_SESSION 里的逐会话加载。"""
    kw = DS_KW.get(name, {})
    if name not in PER_SESSION:
        yield par.get_data(getattr(D, name)(**kw), [subj], return_epochs=True)
        return
    key, all_s = PER_SESSION[name]
    for s in all_s:
        yield par.get_data(getattr(D, name)(**kw, **{key: (s,)}), [subj], return_epochs=True)


def main(name, subj, out, engineering, null=False):
    par = P300()
    n, n_t = N_PER_CHAR[name]
    res = {"dataset": name, "subject": subj, "engineering": engineering, "null": null,
           "seeds": list(range(N_NULL)) if null else list(SEEDS),
           "versions": {m.__name__: m.__version__ for m in (mne, __import__("moabb"), __import__("sklearn"), __import__("pyriemann"))},
           "paradigm": {"fmin": par.fmin, "fmax": par.fmax, "tmin": par.tmin, "tmax": par.tmax, "resample": par.resample},
           "sessions": {}}
    si = 0
    for epochs, labels, meta in loads(name, subj, par):
        si = process(name, subj, res, epochs, labels, meta, n, n_t, engineering, null, si)
        del epochs, labels, meta
    res["max_rss_gb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6
    json.dump(res, open(out, "w"), indent=1, allow_nan=False)


def process(name, subj, res, epochs, labels, meta, n, n_t, engineering, null, si0):
    """处理一次加载里的全部会话，写进 res["sessions"]；返回下一个会话序号。"""
    X = epochs.get_data(copy=False)
    y = (np.asarray(labels) == "Target").astype(int)
    sf = epochs.info["sfreq"]
    win = X.shape[-1] / sf
    if res.setdefault("sfreq", sf) != sf or not np.isclose(res.setdefault("win_s", win), win):
        raise RuntimeError("sfreq/window differ between loads")
    P = pipelines(sf)
    # §3/§4：评测单位 = MOABB 会话（与 WithinSessionEvaluation 一致，合并该会话全部 run）；字符在 run 内恢复
    sess_list = sorted(meta.session.unique())
    for si, sess in enumerate(sess_list, start=si0):
        idx_all, g_all, t_all, runs = [], [], [], {}
        excluded = []
        for ri, run in enumerate(sorted(meta[meta.session == sess].run.unique(), key=run_key)):
            idx = np.asarray(sorted(np.where((meta.session == sess) & (meta.run == run))[0], key=lambda i: epochs.events[i, 0]))
            t = epochs.events[idx, 0] / sf
            g, chk = char_ids(t, y[idx], n, n_t)
            chk["boundary_gap_ge_win"] = gap_ge_win(chk, win)
            runs[str(run)] = chk
            if not (chk["A_multiple"] and chk["B_boundary_gaps"] and chk["C_target_count"]):
                excluded.append(str(run)); continue
            base = (max(g_all[-1]) + 1) if g_all else 0
            idx_all.append(idx); g_all.append(g + base); t_all.append(t + ri * RUN_OFFSET_S)
        sres = {"runs": runs, "excluded_runs": excluded}
        nchar = sum(len(np.unique(x)) for x in g_all)
        sres["n_chars"] = int(nchar)
        if nchar < K:  # 断言 D（会话层面）
            sres["excluded"] = "fewer than K characters after run assertions"
            res["sessions"][str(sess)] = sres
            continue
        idx, g, t = np.concatenate(idx_all), np.concatenate(g_all), np.concatenate(t_all)
        Xs, ys = X[idx], y[idx]
        sres["n"] = int(len(idx))
        if null:
            for r in range(N_NULL):
                yn = null_labels(ys, g, np.random.default_rng([subj, si, r]), r)
                sres[f"null{r}"] = run_arms(P, Xs, yn, g, t, win, engineering, ("R", "C"), [r])
        else:
            sres.update(run_arms(P, Xs, ys, g, t, win, engineering,
                                 ("R", "C", "RG", "Rm") + (("R3",) if name == "BNCI2014_009" else ()), SEEDS))
        res["sessions"][str(sess)] = sres
        print(sess, "done", flush=True)
    return si0 + len(sess_list)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]), sys.argv[3], "--engineering" in sys.argv, "--null" in sys.argv)
