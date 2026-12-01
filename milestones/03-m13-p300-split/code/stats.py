"""M13 统计（登记 §6 v1，未冻结）：数据集等权平均的 Δ，按数据集分层、在被试层重抽的 bootstrap；
每个数据集的重抽离差乘 √(n/(n−1)) 校正小样本区间偏窄。两条管线各用双侧 97.5% 区间（Bonferroni，m=2）。
输入 deltas: {数据集: [每被试 Δ, ...]}。"""
import numpy as np
from scipy.stats import norm, t as student_t

B_DEFAULT, SEED, LEVEL, EQ = 10000, 20261108, 0.975, 0.01


def pooled_mean(deltas):
    return float(np.mean([np.mean(v) for v in deltas.values()]))


def boot(deltas, B=B_DEFAULT, seed=SEED, tcorr=False, level=LEVEL):
    """返回 B 个 bootstrap 合并均值：每个数据集内对被试有放回重抽（离差按 √(n/(n−1)) 放大），再数据集等权平均。
    tcorr=True（只用于单数据集判定）：离差再乘 t(n−1, 1−α/2) / z(1−α/2)，补小样本 t 分布的重尾。"""
    rng = np.random.default_rng(seed)
    out = np.zeros(B)
    for v in deltas.values():
        v = np.asarray(v, float)
        if len(v) < 2 or not np.all(np.isfinite(v)):
            raise ValueError("each dataset needs >=2 finite subject deltas")
        m, n = v.mean(), len(v)
        f = np.sqrt(n / (n - 1))
        if tcorr:
            a = (1 - level) / 2
            f *= student_t.ppf(1 - a, n - 1) / norm.ppf(1 - a)
        out += m + f * (v[rng.integers(0, n, (B, n))].mean(1) - m)
    return out / len(deltas)


def ci(bs, level=LEVEL):
    a = (1 - level) / 2
    return float(np.quantile(bs, a)), float(np.quantile(bs, 1 - a))


def classify(lo, hi, eq=EQ):
    """§6 判定（区间 [lo, hi]，互斥且穷尽）。"""
    if not lo <= hi:
        raise ValueError("interval lower bound above upper bound")
    if lo > eq:
        return "substantial"        # 有实质虚高
    if lo > -eq and hi < eq:
        return "negligible"         # 虚高可忽略（含下界 >0 但上界 <0.01）
    if lo > 0:
        return "positive_undetermined"  # 有正向差异，量级未定
    if hi < -eq:
        return "reverse"            # C 实质高于 R
    return "uncertain"


def per_dataset(deltas, B=B_DEFAULT, seed=SEED, level=LEVEL):
    """§6 异质性保护：每个数据集单独的均值、区间与判定（区间带 t/z 小样本校正）。"""
    return {k: (lambda lo_hi: {"mean": float(np.mean(v)), "n": len(v), "ci": lo_hi, "class": classify(*lo_hi)})(
        ci(boot({k: v}, B, seed, tcorr=True, level=level), level)) for k, v in deltas.items()}
