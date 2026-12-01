"""M15 三种构造（模拟分块 B / 段内平衡 C / 段标签 T）、两种 CV、折内 AUC、置换零分布。

只依赖每个会话的「试次表」与特征矩阵，不读 EEG 文件；登记第 3.2–3.3、6、7 节的可执行版本。
试次表：按会话序号 0…N−1 排好的列表，每项 cond ∈ {"L", "H", "O"}，usable ∈ {True, False}。
特征矩阵：行与试次表一一对应（不可用试次那一行不会被抽到，内容随意）。
"""
import hashlib
import os
import warnings

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

N_SEG = 4
SEG_LABEL = ("L", "H", "L", "H")          # ABAB，重复 r < R_REPS/2
SEG_LABEL_REV = ("H", "L", "H", "L")      # BABA，重复 r ≥ R_REPS/2（登记 3.2 v1.3 反相平衡）
K_MIN = 4
N_FOLDS = 4
R_REPS = 20
MIN_PER_CLASS = {"shuffled": (6, 2), "blockpair": (K_MIN, K_MIN)}  # (训练, 测试) 每类下限，登记第 7 节
N_PERM = 20
CONSTRUCTIONS = ("B", "C", "T")
CVS = ("shuffled", "blockpair")


class IntegrityError(RuntimeError):
    """作业错误：不能当作结构排除，要重跑。"""


def seed(*parts):
    return int(hashlib.sha256("|".join(str(p) for p in parts).encode()).hexdigest()[:8], 16)


def segments(n_trials):
    return np.array_split(np.arange(n_trials), N_SEG)


def common_k(trials):
    """四段共用的 k = 2·⌊min_i min(nL_i, nH_i)/2⌋（登记 3.2）。"""
    m = None
    for seg in segments(len(trials)):
        nl = sum(1 for i in seg if trials[i]["usable"] and trials[i]["cond"] == "L")
        nh = sum(1 for i in seg if trials[i]["usable"] and trials[i]["cond"] == "H")
        m = min(nl, nh) if m is None else min(m, nl, nh)
    return 2 * (m // 2)


def structure_ok(trials):
    """结构准入（只看试次表）：L、H 任一可用数 < 20 或 k < K_MIN → 不合格。返回 (ok, 原因, k)。"""
    nl = sum(1 for t in trials if t["usable"] and t["cond"] == "L")
    nh = sum(1 for t in trials if t["usable"] and t["cond"] == "H")
    if min(nl, nh) < 20:
        return False, f"usable L={nl} H={nh} < 20", None
    k = common_k(trials)
    if k < K_MIN:
        return False, f"k={k} < {K_MIN}", k
    return True, "", k


def seg_labels(r):
    return SEG_LABEL if int(r) < R_REPS // 2 else SEG_LABEL_REV


def draw(trials, k, construction, key):
    """一次抽样（登记 3.2 确定性算法）。key = (数据集, 被试, 会话, r)。
    返回 (入选试次序号升序数组, 标签数组 0/1（H=1）, 段号数组)。"""
    lab = seg_labels(key[-1])
    idx, seg_of = [], []
    for i, seg in enumerate(segments(len(trials))):
        if construction == "B":
            want = {lab[i]: k}
        else:
            want = {"L": k // 2, "H": k // 2}
        for cls, n in want.items():
            cand = sorted(j for j in seg if trials[j]["usable"] and trials[j]["cond"] == cls)
            rng = np.random.default_rng(seed(*key, construction, i, cls))
            pick = rng.choice(np.array(cand), size=n, replace=False)
            idx.extend(int(p) for p in pick)
            seg_of.extend([i] * n)
    order = np.argsort(idx)
    idx = np.array(idx)[order]
    seg_of = np.array(seg_of)[order]
    if construction == "T":
        y = np.array([1 if lab[s] == "H" else 0 for s in seg_of])
    else:
        y = np.array([1 if trials[j]["cond"] == "H" else 0 for j in idx])
    return idx, y, seg_of


def _fit_auc(Xtr, ytr, Xte, yte, min_tr=6, min_te=2):
    if len(set(ytr)) < 2 or len(set(yte)) < 2:
        raise IntegrityError("fold missing a class")
    if min(np.bincount(yte, minlength=2)) < min_te or min(np.bincount(ytr, minlength=2)) < min_tr:
        raise IntegrityError(f"fold class counts train={np.bincount(ytr)} test={np.bincount(yte)}")
    clf = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, solver="lbfgs", max_iter=1000))
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        try:
            clf.fit(Xtr, ytr)
        except ConvergenceWarning as e:
            raise IntegrityError(f"not converged: {e}")
    d = clf.decision_function(Xte)
    if not np.all(np.isfinite(d)) or np.ptp(d) == 0:
        raise IntegrityError("decision values non-finite or constant")
    auc = roc_auc_score(yte, d)
    if not np.isfinite(auc):
        raise IntegrityError("AUC non-finite")
    return auc


def folds(cv, y, seg_of, rs):
    if cv == "shuffled":
        skf = StratifiedKFold(N_FOLDS, shuffle=True, random_state=rs)
        return list(skf.split(np.zeros(len(y)), y))
    if cv == "blockpair":
        a = np.where(seg_of <= 1)[0]
        b = np.where(seg_of >= 2)[0]
        return [(a, b), (b, a)]
    raise ValueError(cv)


def cv_auc(X, y, seg_of, cv, rs):
    """折内 AUC 等权平均（登记 3.1 第 7 条）；顺带断言训练/测试无重叠。"""
    aucs = []
    for tr, te in folds(cv, y, seg_of, rs):
        if np.intersect1d(tr, te).size:
            raise IntegrityError("train/test overlap")
        aucs.append(_fit_auc(X[tr], y[tr], X[te], y[te], *MIN_PER_CLASS[cv]))
    return float(np.mean(aucs))


def session_aucs(trials, X, key3, reps=R_REPS):
    """一个会话：3 构造 × 2 CV × R 次重复的均值 AUC。key3 = (数据集, 被试, 会话)。"""
    ok, why, k = structure_ok(trials)
    if not ok:
        return {"excluded": why, "k": k}
    out = {"k": k, "auc": {}}
    per = {(c, v): [] for c in CONSTRUCTIONS for v in CVS}
    for r in range(reps):
        for c in CONSTRUCTIONS:
            idx, y, seg_of = draw(trials, k, c, (*key3, r))
            for v in CVS:
                rs = seed(*key3, r, c, "cv") % 2**31
                per[(c, v)].append(cv_auc(X[idx], y, seg_of, v, rs))
    for (c, v), vals in per.items():
        if len(vals) != reps:
            raise IntegrityError("missing repetition")
        out["auc"][f"{c}|{v}"] = float(np.mean(vals))
    for v in CVS:
        out["auc"][f"delta|{v}"] = out["auc"][f"B|{v}"] - out["auc"][f"C|{v}"]
    return out


def session_perm(trials, X, key3, n_perm=N_PERM):
    """置换零分布（登记第 6 节）：只用 r=0 的抽样；打乱 CV 整体置换后重建分层折，
    留区组对只在半区内置换。返回 {构造|CV: 20 次置换均值}。"""
    ok, _, k = structure_ok(trials)
    if not ok:
        return None
    res = {}
    for c in CONSTRUCTIONS:
        idx, y, seg_of = draw(trials, k, c, (*key3, 0))
        for v in CVS:
            vals = []
            for j in range(n_perm):
                rng = np.random.default_rng(seed(*key3, c, v, "perm", j))
                yp = y.copy()
                if v == "shuffled":
                    yp = rng.permutation(yp)
                    rs = seed(*key3, c, v, "permcv", j) % 2**31
                else:
                    for half in (seg_of <= 1, seg_of >= 2):
                        yp[half] = rng.permutation(yp[half])
                    rs = 0
                vals.append(cv_auc(X[idx], yp, seg_of, v, rs))
            res[f"{c}|{v}"] = float(np.mean(vals))
    return res


def balance(trials, k, key3, reps=R_REPS):
    """平衡诊断（登记 3.5，描述、不用于判定）。对每种构造、每次重复，按 draw 的同一抽样记录：
    rel_pos 段内相对位置均值（段内序号 / (段长 − 1)）；prev_L/prev_H/prev_O/prev_none 前一试次条件的比例
    （前一试次 = 同一 run 内会话序列的上一个试次，含不可用试次；run 内第一个试次记 none）；
    run_edge 距最近 run 边界的试次数均值（min(run 内序号, run 长 − 1 − run 内序号)；ds003523 每会话一个 run，
    即距会话首尾）；idx 被选试次原始序号均值；runs 入选试次按文件名原始 run 号的计数（键为会话保留的全部 run 号，
    未入选记 0）。
    返回 {构造: [每次重复一个 dict]}。"""
    seg_pos = {}
    for seg in segments(len(trials)):
        for p, j in enumerate(seg):
            seg_pos[int(j)] = p / max(len(seg) - 1, 1)
    out = {c: [] for c in CONSTRUCTIONS}
    run_labels = sorted({t["run_label"] for t in trials})  # 会话实际保留的全部 run；未入选的记 0
    for r in range(reps):
        for c in CONSTRUCTIONS:
            idx, _, _ = draw(trials, k, c, (*key3, r))
            prev = []
            for j in idx:
                t = trials[j]
                prev.append("none" if t["pos_in_run"] == 0 else trials[j - 1]["cond"])
            n = len(idx)
            out[c].append({"rel_pos": float(np.mean([seg_pos[int(j)] for j in idx])),
                           **{f"prev_{x}": prev.count(x) / n for x in ("L", "H", "O", "none")},
                           "run_edge": float(np.mean([min(trials[j]["pos_in_run"],
                                                          trials[j]["n_in_run"] - 1 - trials[j]["pos_in_run"])
                                                      for j in idx])),
                           "idx": float(np.mean(idx)),
                           "runs": {str(x): sum(1 for j in idx if trials[j]["run_label"] == x) for x in run_labels}})
    return out
