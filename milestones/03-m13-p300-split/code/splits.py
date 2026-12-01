"""M13 划分工具（草案，未冻结）：从闪烁时间恢复字符分组，构造三种划分。
R  = 按 epoch 随机分层 k 折（MOABB 默认）
C  = 按字符分组 k 折（同一字符的全部闪烁在同一折）
RG = R 的训练集剔除与任一测试 epoch 时间窗重叠的 epoch（只去窗口重叠，保留同字符慢漂移）"""
import numpy as np
from sklearn.model_selection import StratifiedKFold


def char_groups(onsets_s, gap_s=1.0):
    """按相邻闪烁间隔 > gap_s 切段，返回每个 epoch 的字符编号（0 起）。onsets_s 须按时间升序。"""
    onsets_s = np.asarray(onsets_s, float)
    if np.any(np.diff(onsets_s) < 0):
        raise ValueError("onsets not sorted")
    return np.r_[0, np.cumsum(np.diff(onsets_s) > gap_s)].astype(int)


def split_R(y, k=5, seed=0):
    return list(StratifiedKFold(k, shuffle=True, random_state=seed).split(np.zeros(len(y)), y))


def split_C(y, groups, k=5, seed=0):
    """字符分组 k 折，时间分层（登记 §4 v1）：字符按时间顺序每连续 k 个为一块，块内随机一一分到 k 折；
    尾块 r<k 个字符随机分到 r 个不同的折。groups 的编号须按时间递增（char_groups / char_ids 的输出满足）。"""
    rng = np.random.default_rng(seed)
    u = np.unique(groups)
    if len(u) < k:
        raise ValueError("fewer characters than folds")
    fold = {}
    for b in range(0, len(u), k):
        blk = u[b:b + k]
        for ch, f in zip(blk, rng.permutation(k)[:len(blk)]):
            fold[ch] = f
    fg = np.array([fold[v] for v in groups])
    idx = np.arange(len(y))
    return [(idx[fg != f], idx[fg == f]) for f in range(k)]


def split_RG(y, onsets_s, win_s, k=5, seed=0):
    """R 划分后，从训练集剔除窗口 [t, t+win_s) 与任一测试窗重叠的 epoch。"""
    t = np.asarray(onsets_s, float)
    out = []
    for tr, te in split_R(y, k, seed):
        te_t = np.sort(t[te])
        # 训练 epoch 与最近测试 epoch 的起点距离 < win_s 即重叠
        idx = np.searchsorted(te_t, t[tr])
        lo = np.abs(t[tr] - te_t[np.clip(idx - 1, 0, len(te_t) - 1)])
        hi = np.abs(t[tr] - te_t[np.clip(idx, 0, len(te_t) - 1)])
        keep = np.minimum(lo, hi) >= win_s
        out.append((tr[keep], te))
    return out


def split_Rm(y, rg_folds, k=5, seed=0):
    """RG 的样本量对照：与 split_R(y, k, seed) 同折，训练集随机下采样到与对应 RG 折相同的各类数量。"""
    rng = np.random.default_rng(seed + 1000)
    out = []
    for (tr, te), (tr_g, te_g) in zip(split_R(y, k, seed), rg_folds):
        if not np.array_equal(te, te_g):
            raise ValueError("RG folds do not match R folds")
        keep = []
        for c in (0, 1):
            pool = tr[y[tr] == c]
            keep.append(rng.choice(pool, int(np.sum(y[tr_g] == c)), replace=False))
        out.append((np.sort(np.concatenate(keep)), te))
    return out
