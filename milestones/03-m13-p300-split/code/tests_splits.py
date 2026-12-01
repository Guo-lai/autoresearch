"""splits.py 的合成数据反例测试（不看真实分类结果）。--mutations 把各函数置成错误版本，确认测试会失败。"""
import sys
import numpy as np
import splits as S


def synth(n_char=35, n_flash=120, isi=0.25, pause=12.0, p_t=1 / 6, seed=0):
    rng = np.random.default_rng(seed)
    t, y, c, now = [], [], [], 0.0
    for ch in range(n_char):
        for f in range(n_flash):
            t.append(now); y.append(int(rng.random() < p_t)); c.append(ch); now += isi
        now += pause
    return np.array(t), np.array(y), np.array(c)


def run_tests():
    t, y, c = synth()
    fails = []
    g = S.char_groups(t)
    if not np.array_equal(g, c):
        fails.append("char_groups 未恢复字符")
    try:
        S.char_groups(t[::-1]); fails.append("未排序未报错")
    except ValueError:
        pass
    for name, sp in [("R", S.split_R(y)), ("C", S.split_C(y, g)), ("RG", S.split_RG(y, t, 1.0))]:
        te_all = np.concatenate([te for _, te in sp])
        if sorted(te_all.tolist()) != list(range(len(y))):
            fails.append(f"{name} 测试折未恰好覆盖全部 epoch")
        for tr, te in sp:
            if np.intersect1d(tr, te).size:
                fails.append(f"{name} 训练测试相交"); break
    for tr, te in S.split_C(y, g):
        if np.intersect1d(g[tr], g[te]).size:
            fails.append("C 同一字符跨折"); break
    for tr, te in S.split_RG(y, t, 1.0):
        d = np.abs(t[tr][:, None] - t[te][None, :]).min()
        if d < 1.0 - 1e-9:
            fails.append("RG 训练窗与测试窗重叠"); break
        if len(tr) == 0:
            fails.append("RG 训练集为空"); break
    # C 时间分层：每个完整的连续 5 字符块各折恰一个字符；尾块字符落在不同折；种子改变划分
    u = np.unique(g)
    fold_of = {}
    for f, (_, te) in enumerate(S.split_C(y, g, 5, 0)):
        for ch in np.unique(g[te]):
            fold_of[ch] = f
    for b in range(0, len(u), 5):
        blk = [fold_of[ch] for ch in u[b:b + 5]]
        if len(set(blk)) != len(blk):
            fails.append("C 连续块内两个字符同折（未时间分层）"); break
    parts = {tuple(sorted(tuple(np.unique(g[te])) for _, te in S.split_C(y, g, 5, s))) for s in range(5)}
    if len(parts) < 5:
        fails.append("C 不同种子给出相同划分")
    t2, y2, c2 = synth(n_char=6, n_flash=96)
    sp = S.split_C(y2, c2, 5, 0)
    if sorted(len(np.unique(c2[te])) for _, te in sp) != [1, 1, 1, 1, 2]:
        fails.append("C 6 字符尾块分配错")
    rg = S.split_RG(y, t, 1.0)
    for (tr_m, te_m), (tr_g, te_g) in zip(S.split_Rm(y, rg), rg):
        if not np.array_equal(te_m, te_g):
            fails.append("Rm 测试折与 RG 不同"); break
        if np.bincount(y[tr_m], minlength=2).tolist() != np.bincount(y[tr_g], minlength=2).tolist():
            fails.append("Rm 各类训练量与 RG 不同"); break
        if np.intersect1d(tr_m, te_m).size:
            fails.append("Rm 训练测试相交"); break
    return fails


MUTATIONS = {
    "char_groups_noop": lambda: setattr(S, "char_groups", lambda o, gap_s=1.0: np.zeros(len(o), int)),
    "C_groupkfold_v0": lambda: setattr(S, "split_C", lambda y, g, k=5, seed=0: list(__import__("sklearn.model_selection", fromlist=["GroupKFold"]).GroupKFold(k).split(np.zeros(len(y)), y, (np.random.default_rng(seed).permutation(len(np.unique(g))))[g]))),
    "C_rotate_only": lambda: setattr(S, "split_C", lambda y, g, k=5, seed=0: [(np.where((g + seed) % k != f)[0], np.where((g + seed) % k == f)[0]) for f in range(k)]),
    "C_is_R": lambda: setattr(S, "split_C", lambda y, g, k=5, seed=0: S.split_R(y, k, seed)),
    "RG_is_R": lambda: setattr(S, "split_RG", lambda y, o, w, k=5, seed=0: S.split_R(y, k, seed)),
    "Rm_full_train": lambda: setattr(S, "split_Rm", lambda y, rg, k=5, seed=0: S.split_R(y, k, seed)),
    "R_overlap": lambda: setattr(S, "split_R", (lambda f: lambda y, k=5, seed=0: [(np.r_[tr, te[:1]], te) for tr, te in f(y, k, seed)])(S.split_R)),
}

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
            print(f"mutation {m}: {'caught' if caught else 'MISSED'}")
            ok &= caught
        importlib.reload(S)
    sys.exit(0 if ok else 1)
