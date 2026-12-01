"""§7 合成数据正/负对照（登记 v1）：用实际划分（splits.py）+ 管线 P2 的同构（缩放 + 收缩 LDA），
检验划分臂之间的差能否被识别出来。--mutations 把 split_C 换成 R，确认正对照会失败。
生成模型：x = y·(a·T0 + b·T_c) + B_c + 噪声；T0 共有目标模板，T_c 字符特异目标模板（随机方向），
B_c 字符基线（与标签无关）。三种情形：纯零（b=0、无基线）期望 R ≈ C；字符特异模板（b>0）期望合并与
字符内 AUC 都 R > C；只有字符基线（b=0）期望合并 AUC R > C（C 的训练协方差没见过测试字符的基线方向），
字符内 AUC 的差只记录——这条是「与标签无关的字符层干扰也会造成虚高」的合成证据，不是缺陷。"""
import sys
import numpy as np
from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
import splits as S


def session(b, n_char=20, n_flash=60, n_t=10, d=64, a=0.25, base=1.0, seed=0):
    rng = np.random.default_rng(seed)
    T0 = rng.standard_normal(d) / np.sqrt(d)
    X, y, g = [], [], []
    for c in range(n_char):
        Tc, Bc = rng.standard_normal(d) / np.sqrt(d), base * rng.standard_normal(d) / np.sqrt(d)
        yc = rng.permutation(np.r_[np.ones(n_t, int), np.zeros(n_flash - n_t, int)])
        X.append(yc[:, None] * (a * T0 + b * Tc) + Bc + 0.15 * rng.standard_normal((n_flash, d)))
        y.append(yc); g.append(np.full(n_flash, c))
    return np.vstack(X), np.concatenate(y), np.concatenate(g)


def auc(X, y, g, folds):
    """返回 (折内合并 AUC, 字符×折内 AUC) 的折平均，与 audit.score 同口径。"""
    v, w = [], []
    for tr, te in folds:
        clf = make_pipeline(StandardScaler(), LinearDiscriminantAnalysis(solver="lsqr", shrinkage="auto")).fit(X[tr], y[tr])
        s = clf.decision_function(X[te])
        v.append(roc_auc_score(y[te], s))
        w += [roc_auc_score(y[te][g[te] == c], s[g[te] == c]) for c in np.unique(g[te]) if len(np.unique(y[te][g[te] == c])) == 2]
    return float(np.mean(v)), float(np.mean(w))


def delta(b, base, n_sim=20):
    out = []
    for s in range(n_sim):
        X, y, g = session(b, base=base, seed=s)
        r, c = auc(X, y, g, S.split_R(y, 5, s)), auc(X, y, g, S.split_C(y, g, 5, s))
        out.append((r[0] - c[0], r[1] - c[1]))
    out = np.array(out)
    return out.mean(0), out.std(0, ddof=1) / np.sqrt(n_sim)


def run_tests():
    fails = []
    for name, b, base in (("null", 0.0, 0.0), ("template", 0.5, 0.0), ("baseline", 0.0, 1.0)):
        (dp, dw), (sp, sw) = delta(b, base)
        print(f"  {name}: pooled Δ={dp:.4f}±{sp:.4f}  within-char Δ={dw:.4f}±{sw:.4f}")
        if name == "null" and not (abs(dp) < 0.01 and abs(dw) < 0.01):
            fails.append(f"纯零对照 R−C 偏离 0（{dp:.4f}, {dw:.4f}）")
        if name == "template" and not (dp > 0.02 and dw > 2 * sw):
            fails.append(f"字符特异模板正对照未识别出 R > C（{dp:.4f}, {dw:.4f}）")
        if name == "baseline" and not dp > 0.01:
            fails.append(f"字符基线（与标签无关）正对照未识别出合并 AUC 的 R > C（{dp:.4f}）")
    return fails


MUTATIONS = {"C_is_R": lambda: setattr(S, "split_C", lambda y, g, k=5, seed=0: S.split_R(y, k, seed + 99))}

if __name__ == "__main__":
    f = run_tests()
    print("base:", "PASS" if not f else f)
    ok = not f
    if "--mutations" in sys.argv:
        import importlib
        for m, apply in MUTATIONS.items():
            importlib.reload(S); apply()
            try:
                caught = bool(run_tests())
            except Exception:
                caught = True
            print(f"mutation {m}:", "caught" if caught else "MISSED")
            ok &= caught
    sys.exit(0 if ok else 1)
