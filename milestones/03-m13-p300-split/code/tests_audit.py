"""audit.py 关键小函数的合成反例测试（不读数据）；--mutations 换成复核指出过的错误版本，确认测试会失败。"""
import sys
import numpy as np
import audit as A
import splits


class Lin:  # 极简可预测打分器：分数 = 第 0 个特征
    def fit(self, X, y):
        return self

    def decision_function(self, X):
        return X[:, 0]


def run_tests():
    fails = []
    rng = np.random.default_rng(1)
    # 1. 训练集某类 < 10 → 不拟合、AUC 为 None、标记 skipped
    y = np.r_[np.ones(15, int), np.zeros(100, int)]
    X = rng.standard_normal((115, 3))
    a, v, f = A.score(Lin(), X, y, np.r_[0:9, 15:80], np.r_[9:15, 80:115], False)
    if a is not None or not f["skipped_small_train"]:
        fails.append("训练正例 9 个时仍拟合")
    # 2. 字符内 AUC 跨折扁平等权：构造各折格数不等（6 个试次 5 折：一折 2 格），与逐格手算的扁平均值比较
    n, nt = 12, 2
    g = np.repeat(np.arange(6), n)
    y = np.tile(np.r_[np.ones(nt, int), np.zeros(n - nt, int)], 6)
    X = (y[:, None] * rng.uniform(0, 2, (len(y), 1)) + rng.standard_normal((len(y), 1)))
    A.K, A.MIN_TRAIN_CLASS = 5, 1
    out = A.run_arms({"L": lambda: Lin()}, X, y, g, np.arange(len(y)) * 0.25, 0.2, False, ("R", "C"), [0])
    cells = []
    for tr, te in splits.split_C(y, g, 5, 0):
        s = X[te, 0]
        from sklearn.metrics import roc_auc_score
        cells += [roc_auc_score(y[te][g[te] == c], s[g[te] == c]) for c in np.unique(g[te])]
    if abs(out["L/C"]["auc_within_char"] - np.mean(cells)) > 1e-12 or out["L/C"]["n_within_char_cells"] != 6:
        fails.append("字符内 AUC 不是格等权扁平平均")
    A.MIN_TRAIN_CLASS = 10
    # 3. 负对照标签：对实际种子 r 的 R、C 划分每折训练每类 ≥ MIN_TRAIN_CLASS、测试两类都有
    g = np.repeat(np.arange(10), 20)
    ys = np.zeros(200, int)
    for r in range(5):
        yn = A.null_labels(ys + (rng.random(200) < 0.08), g, np.random.default_rng([3, r]), r)
        for sp in (splits.split_R(yn, 5, r), splits.split_C(yn, g, 5, r)):
            for tr, te in sp:
                if np.bincount(yn[tr], minlength=2).min() < A.MIN_TRAIN_CLASS or len(np.unique(yn[te])) < 2:
                    fails.append(f"null_labels 种子 {r} 有单类折"); break
    # 4. run 顺序按数值：9 在 10 前，0train 在 1test 前
    if (sorted(["10", "9", "1"], key=A.run_key) != ["1", "9", "10"] or sorted(["1test", "0train"], key=A.run_key) != ["0train", "1test"]
            or sorted(["run_10", "run_2"], key=A.run_key) != ["run_2", "run_10"]):
        fails.append("run_key 不是数值序")
    # 5. 边界间隔诊断
    if A.gap_ge_win({"min_boundary_gap_s": 0.9}, 1.0) is not False or A.gap_ge_win({"min_boundary_gap_s": None}, 1.0) is not None:
        fails.append("gap_ge_win 错")
    # 6. 空 run 不能通过断言 A
    if A.char_ids(np.array([]), np.array([], int), 12, 2)[1]["A_multiple"]:
        fails.append("空 run 通过断言 A")
    # 7. 非有限分数：不算 AUC（不崩），臂记无值并带标记
    y = np.tile(np.r_[np.ones(20, int), np.zeros(80, int)], 2)
    X = rng.standard_normal((200, 1)); X[3, 0] = np.nan
    out = A.run_arms({"L": lambda: Lin()}, X, y, np.repeat(np.arange(10), 20), np.arange(200) * 0.25, 0.2, False, ("R", "C"), [0])
    if out["L/R"]["auc"] is not None or not out["L/R"]["flags_any_nonfinite"]:
        fails.append("非有限分数仍给出 AUC")
    # 8. 常数分数：同样不算 AUC，臂记无值并带标记（§5 v4）
    out = A.run_arms({"L": lambda: Const()}, rng.standard_normal((200, 1)), y, np.repeat(np.arange(10), 20), np.arange(200) * 0.25, 0.2, False, ("R", "C"), [0])
    if out["L/R"]["auc"] is not None or not out["L/R"]["flags_any_constant_scores"]:
        fails.append("常数分数仍给出 AUC")
    # 9. 0 或 1 个闪烁的 run：阈值有限（不把 NaN 写进结果文件，§3 v5），且断言 A 不过
    for m in (0, 1):
        chk = A.char_ids(np.arange(m) * 0.25, np.zeros(m, int), 12, 2)[1]
        if not np.isfinite(chk["boundary_thr_s"]) or chk["A_multiple"]:
            fails.append(f"{m} 个闪烁的 run 阈值非有限或通过断言 A")
    return fails


class Const:
    def fit(self, X, y):
        return self

    def decision_function(self, X):
        return np.zeros(len(X))


def _mean_of_means():
    orig = A.run_arms

    def f(P, Xs, ys, g, t, win, eng, names, seeds):
        out = orig(P, Xs, ys, g, t, win, eng, names, seeds)
        for k in out:  # 复核指出的旧实现：先折内平均再折间平均
            folds = splits.split_C(ys, g, A.K, seeds[0]) if k.endswith("/C") else splits.split_R(ys, A.K, seeds[0])
            per = []
            for tr, te in folds:
                _, v, _ = A.score(P["L"](), Xs, ys, tr, te, False, g)
                if v:
                    per.append(np.mean(v))
            out[k]["auc_within_char"] = float(np.mean(per))
        return out
    A.run_arms = f


def _null_seed0():
    orig = A.null_labels
    A.null_labels = lambda ys, g, rng, seed: orig(ys, g, rng, 0)


def _null_two_class_only():  # v2 实现：训练折只要求两类都有
    def f(ys, g, rng, seed):
        p = ys.mean()
        for _ in range(100):
            yn = (rng.random(len(ys)) < p).astype(int)
            if A.K <= yn.sum() <= len(yn) - A.K and all(len(np.unique(yn[tr])) == 2 and len(np.unique(yn[te])) == 2
                   for sp in (splits.split_R(yn, A.K, seed), splits.split_C(yn, g, A.K, seed)) for tr, te in sp):
                return yn
        raise RuntimeError
    A.null_labels = f


def _empty_run_ok():
    orig = A.char_ids

    def f(t, y, n, nt):
        g, chk = orig(t, y, n, nt)
        chk["A_multiple"] = bool(len(t) % n == 0)
        return g, chk
    A.char_ids = f


def _nonfinite_scored():  # v2 实现：非有限分数照样调 roc_auc_score（会崩，整名被试作业中断）
    orig = A.score

    def f(clf, X, y, tr, te, eng, char=None):
        a, v, fl = orig(clf, X, y, tr, te, eng, char)
        if fl.get("nonfinite") and not eng:
            from sklearn.metrics import roc_auc_score
            a = roc_auc_score(y[te], clf.decision_function(X[te]))
        return a, v, fl
    A.score = f


def _constant_scored():  # v3 实现：常数分数照样算 AUC（得 0.5），臂不记无值
    orig = A.score

    def f(clf, X, y, tr, te, eng, char=None):
        a, v, fl = orig(clf, X, y, tr, te, eng, char)
        if fl.get("constant_scores") and not fl.get("nonfinite") and not fl.get("skipped_small_train") and not eng:
            from sklearn.metrics import roc_auc_score
            a = float(roc_auc_score(y[te], clf.decision_function(X[te])))
            fl = {**fl, "constant_scores": False}  # 模拟 v3：void 不看常数标记
        return a, v, fl
    A.score = f


def _nan_thr():  # v4 实现：m<2 时阈值为 NaN
    orig = A.char_ids

    def f(t, y, n, nt):
        g, chk = orig(t, y, n, nt)
        if len(t) < 2:
            chk["boundary_thr_s"] = float("nan")
        return g, chk
    A.char_ids = f


MUTATIONS = {
    "nan_thr": _nan_thr,
    "constant_scored": _constant_scored,
    "null_two_class_only": _null_two_class_only,
    "empty_run_ok": _empty_run_ok,
    "nonfinite_scored": _nonfinite_scored,
    "no_skip": lambda: setattr(A, "MIN_TRAIN_CLASS", 0),
    "within_char_mean_of_means": _mean_of_means,
    "null_seed0": _null_seed0,
    "run_key_str": lambda: setattr(A, "run_key", str),
    "gap_always_true": lambda: setattr(A, "gap_ge_win", lambda chk, win: True),
}

if __name__ == "__main__":
    f = run_tests()
    print("base:", "PASS" if not f else f)
    ok = not f
    if "--mutations" in sys.argv:
        import importlib
        for m, apply in MUTATIONS.items():
            importlib.reload(A); apply()
            try:
                caught = bool(run_tests())
            except Exception:
                caught = True
            print(f"mutation {m}:", "caught" if caught else "MISSED")
            ok &= caught
    sys.exit(0 if ok else 1)
