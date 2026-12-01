"""stats.py 的合成数据反例测试；--mutations 把各函数换成错误版本，确认测试会失败。"""
import sys
import numpy as np
import stats as S


def run_tests():
    fails = []
    rng = np.random.default_rng(0)
    # 等权：大数据集不能主导
    if abs(S.pooled_mean({"big": [0.0] * 50, "small": [0.04] * 6}) - 0.02) > 1e-12:
        fails.append("pooled_mean 不是数据集等权")
    # 判定表：逐格（含复核指出的跨零区间反例 [-0.005, 0.015]）
    table = [((0.011, 0.03), "substantial"), ((-0.005, 0.005), "negligible"), ((0.002, 0.009), "negligible"),
             ((0.003, 0.02), "positive_undetermined"), ((-0.005, 0.015), "uncertain"), ((-0.005, 0.020), "uncertain"),
             ((-0.03, -0.012), "reverse"), ((-0.03, 0.0), "uncertain"), ((0.0, 0.01), "uncertain"), ((-0.01, 0.005), "uncertain")]
    for (lo, hi), want in table:
        if S.classify(lo, hi) != want:
            fails.append(f"classify{(lo, hi)} != {want}")
    # 明显虚高 / 零效应 / 反向，走完整 bootstrap
    for mu, want in ((0.03, "substantial"), (0.0, "negligible"), (-0.03, "reverse")):
        d = {k: (mu + 0.003 * rng.standard_normal(10)).tolist() for k in "abc"}
        if S.classify(*S.ci(S.boot(d, B=2000))) != want:
            fails.append(f"bootstrap 判定 mu={mu} 错")
    # 默认区间是 97.5%
    bs = np.linspace(0, 1, 100001)
    lo, hi = S.ci(bs)
    if abs(lo - 0.0125) > 1e-3 or abs(hi - 0.9875) > 1e-3:
        fails.append("默认区间不是 97.5%")
    # 小样本校正：n=7 时 bootstrap 标准差 ≈ 样本标准误 s/√n（不偏窄）
    v = rng.standard_normal(7)
    sd = S.boot({"a": v.tolist()}, B=20000).std()
    if abs(sd / (v.std(ddof=1) / np.sqrt(7)) - 1) > 0.05:
        fails.append("小样本 bootstrap 未校正（偏窄）")
    # 单数据集异质性：合并可忽略，但某数据集实质虚高必须被报出
    d = {"a": (0.04 + 0.003 * rng.standard_normal(10)).tolist(), "b": (-0.02 + 0.003 * rng.standard_normal(10)).tolist(),
         "c": (-0.02 + 0.003 * rng.standard_normal(10)).tolist()}
    if S.per_dataset(d, B=2000)["a"]["class"] != "substantial":
        fails.append("per_dataset 未报出单数据集实质虚高")
    # 单数据集区间带 t/z 校正：n=7 时宽度约为不校正时的 t(6,0.9875)/z(0.9875) ≈ 1.33 倍
    v = (0.01 * rng.standard_normal(7)).tolist()
    w0 = np.diff(S.ci(S.boot({"a": v}, B=20000)))[0]
    lo, hi = S.per_dataset({"a": v}, B=20000)["a"]["ci"]
    if abs((hi - lo) / w0 - 1.33) > 0.06:
        fails.append("per_dataset 区间未做 t/z 小样本校正")
    # 判定拒绝下界高于上界的区间
    try:
        S.classify(0.02, 0.01); fails.append("classify 接受了 lo > hi")
    except ValueError:
        pass
    # 可复现、拒绝坏输入
    d = {k: (0.001 * rng.standard_normal(10)).tolist() for k in "abc"}
    if not np.array_equal(S.boot(d, B=100), S.boot(d, B=100)):
        fails.append("bootstrap 不可复现")
    for bad in ({"a": [0.1, float("nan")], "b": [0, 0]}, {"a": [0.1], "b": [0, 0]}):
        try:
            S.boot(bad, B=10); fails.append("坏输入未报错")
        except ValueError:
            pass
    return fails


MUTATIONS = {
    "pooled_by_subject": lambda: setattr(S, "pooled_mean", lambda d: float(np.mean(sum(map(list, d.values()), [])))),
    "classify_v0_or_branch": lambda: setattr(S, "classify", (lambda f: lambda lo, hi, eq=0.01: "positive_undetermined" if (hi >= eq and lo > -eq and f(lo, hi) == "uncertain") else f(lo, hi))(S.classify)),
    "no_small_sample_fix": lambda: setattr(S, "boot", (lambda: lambda d, B=10000, seed=S.SEED: (lambda rng: sum(np.asarray(v, float)[rng.integers(0, len(v), (B, len(v)))].mean(1) for v in d.values()) / len(d))(np.random.default_rng(seed)))()),
    "ci_95": lambda: setattr(S, "ci", lambda bs, level=0.95: (float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975)))),
    "per_dataset_no_tcorr": lambda: setattr(S, "boot", (lambda f: lambda d, B=10000, seed=S.SEED, tcorr=False, level=S.LEVEL: f(d, B, seed))(S.boot)),
    "classify_no_order_check": lambda: setattr(S, "classify", (lambda f: lambda lo, hi, eq=0.01: f(min(lo, hi), max(lo, hi), eq))(S.classify)),
    "boot_unseeded": lambda: setattr(S, "boot", (lambda f: lambda d, B=10000, seed=None: f(d, B, np.random.SeedSequence().entropy % 2**32))(S.boot)),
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
            print(f"mutation {m}:", "caught" if caught else "MISSED")
            ok &= caught
    sys.exit(0 if ok else 1)
