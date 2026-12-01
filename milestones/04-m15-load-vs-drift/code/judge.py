"""M15 判定（登记第 5 节）与完整性校验（第 7 节）。"""
import numpy as np
from scipy import stats

DELTA = 0.03
N_TESTS = 4
CONF = 1 - 0.05 / N_TESTS
MIN_FRAC = 0.80


def t_interval(x, conf=CONF):
    x = np.asarray(x, dtype=float)
    n = len(x)
    q = stats.t.ppf(1 - (1 - conf) / 2, n - 1)
    h = q * x.std(ddof=1) / np.sqrt(n)
    return float(x.mean() - h), float(x.mean() + h)


def label(lo, hi, d=DELTA):
    """顺序取第一个符合的标签（登记第 5 节 1–8）。"""
    inside = lo > -d and hi < d
    if inside and lo > 0:
        return "正向，但等效范围内"
    if inside and hi < 0:
        return "反向，但等效范围内"
    if inside:
        return "实用等效于 0"
    if lo > d:
        return "正向，超过实质阈"
    if lo > 0:
        return "正向，是否达实质阈不确定"
    if hi < -d:
        return "反向，超过实质阈"
    if hi < 0:
        return "反向，是否达实质阈不确定"
    return "方向不确定"


def check_complete(confirm, results, sessions_expected, dev):
    """results: {被试: {"sessions": {会话: dict 或 None}, "valid": bool}}。
    sessions_expected: {被试: [结构合格会话]}。不全时抛 ValueError（该数据集不下结论）。"""
    extra = set(results) - set(confirm)
    if extra:
        raise ValueError(f"名单外被试: {sorted(extra)}")
    if set(results) & set(dev):
        raise ValueError("开发集被试混入确认集结果")
    valid = [s for s in confirm if results.get(s, {}).get("valid")]
    if len(valid) < MIN_FRAC * len(confirm):
        raise ValueError(f"有效被试 {len(valid)}/{len(confirm)} < 80%")
    n_exp = sum(len(v) for v in sessions_expected.values())
    n_done = sum(1 for s, v in sessions_expected.items() for ses in v
                 if results.get(s, {}).get("sessions", {}).get(ses) is not None)
    if n_exp == 0 or n_done < MIN_FRAC * n_exp:
        raise ValueError(f"完成会话 {n_done}/{n_exp} < 80%")
    return valid
