"""M15 管线（登记 3.1）：读 BIDS EEG → 每 run 带通 1–40 Hz、平均参考、重采样 250 Hz →
刺激 onset 后 [0.5, 2.0) s 截窗（不称保持期，登记 v1.3） → Welch θ/α/β log10 功率。输出每会话的试次表与特征矩阵。

试次表按「run 号升序、run 内 onset 升序」排序（登记第 2 节试次序列定义），包含三种条件与 bad_trial。
"""
import csv
import os
import re
import threading
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import mne
import numpy as np
from mne.io.eeglab import eeglab as _EEGLAB
from scipy.signal import welch

SFREQ = 250.0
WIN = (125, 500)  # 样点 [s0+125, s0+500)
BANDS = ((4, 7), (8, 12), (13, 30))

COND_003523 = {"S  1": "L", "S  3": "H", "S  2": "O"}
COND_004117 = {"3": "L", "7": "H", "5": "O"}


def _read_tsv(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def events_003523(ev_path):
    out = []
    for r in _read_tsv(ev_path):
        if r["trial_type"].startswith("Stim Onset"):
            v = r["value"]
            if v not in COND_003523:
                raise ValueError(f"unknown stim value {v!r} in {ev_path}")
            out.append({"onset": float(r["onset"]), "cond": COND_003523[v], "bad": False, "src_id": len(out)})
    return out


def events_004117(ev_path):
    """每个试次一个位置（含 bad_trial，保留占位）；onset 取 show_dash（保持期开始），
    没有 show_dash 的试次（如 bad_trial）只占位、不可用。trial 号 0 的游离事件不算试次。"""
    by_trial = {}
    for r in _read_tsv(ev_path):
        if r["trial"] in ("0", "n/a", ""):
            continue
        t = int(r["trial"])
        d = by_trial.setdefault(t, {"onset": None, "cond": COND_004117.get(r["memory_cond"], "O"),
                                    "bad": False, "first": float(r["onset"])})
        if r.get("task_role") == "bad_trial":
            d["bad"] = True
        if r["event_type"] == "show_dash":
            d["onset"] = float(r["onset"])
    out = []
    for t in sorted(by_trial):
        d = by_trial[t]
        if d["onset"] is None:
            d["bad"] = True
            d["onset"] = d["first"]
        out.append({"onset": d["onset"], "cond": d["cond"], "bad": d["bad"], "src_id": t})
    return out


_EEGLAB_LOCK = threading.Lock()
_CLM_ORIG = _EEGLAB._check_load_mat  # 导入时取得的原函数；每次读入前核对它仍在原位


def _empty_chaninfo(x):
    """只认已复现的表示：0 长度 uint8 一维数组（MATLAB 空结构经 pymatreader 读入的样子）。"""
    return isinstance(x, np.ndarray) and x.dtype == np.uint8 and x.shape == (0,)


def read_eeglab(set_path):
    """mne 1.13.2 的 read_raw_eeglab 假定 .set 里的 chaninfo 是结构体并调用 .get；ds003523 sub-050/ses-02、
    sub-058/ses-02 里它是 0 长度 uint8 数组，读入抛 AttributeError（DEVIATIONS 第 2 条）。只在 chaninfo 恰为这种
    空数组时换成空字典（chaninfo 在 mne 里只用来取基准点坐标，不进信号）；其他非字典表示不动、照旧报错。
    实现是在一次读入期间临时替换 mne 模块里的 _check_load_mat：用非阻塞锁拒绝嵌套与并发调用，替换前核对原函数
    仍在原位，结束（含异常）恢复。本项目读 EEGLAB 只经此函数（tests_prerun.py 断言），每个会话是单进程串行读入。"""
    if not _EEGLAB_LOCK.acquire(blocking=False):
        raise RuntimeError("read_eeglab: nested or concurrent call refused")
    try:
        if _EEGLAB._check_load_mat is not _CLM_ORIG:
            raise RuntimeError("read_eeglab: mne _check_load_mat is not the original function")

        def _fixed(*a, **k):
            eeg = _CLM_ORIG(*a, **k)
            if "chaninfo" in eeg and _empty_chaninfo(eeg["chaninfo"]):
                eeg["chaninfo"] = {}
            return eeg

        _EEGLAB._check_load_mat = _fixed
        try:
            return mne.io.read_raw_eeglab(set_path, preload=True, verbose="error")
        finally:
            _EEGLAB._check_load_mat = _CLM_ORIG
    finally:
        _EEGLAB_LOCK.release()


def preprocess(set_path, eeg_picks=None):
    raw = read_eeglab(set_path)
    if eeg_picks is not None:
        raw.pick(eeg_picks)
    else:
        raw.pick("eeg")
    raw.filter(1.0, 40.0, method="fir", fir_design="firwin", l_trans_bandwidth=1.0,
               h_trans_bandwidth=10.0, phase="zero", verbose="error")
    raw.set_eeg_reference("average", projection=False, verbose="error")
    raw.resample(SFREQ, verbose="error")
    return raw.get_data()


def band_logpower(seg):
    f, p = welch(seg, fs=SFREQ, nperseg=250, noverlap=125, window="hann", detrend="constant", axis=-1)
    feats = [p[:, (f >= lo) & (f <= hi)].mean(axis=1) for lo, hi in BANDS]
    return np.log10(np.stack(feats, axis=1) + 1e-20).ravel()


def session_features(runs):
    """runs: [(set_path, events list, eeg_picks)]，已按 run 号升序。返回 (trials, X)。"""
    trials, rows, dim = [], [], None
    for ri, (set_path, evs, picks) in enumerate(runs):
        m = re.search(r"_run-(\d+)_", Path(set_path).name)
        run_label = int(m.group(1)) if m else 1  # 文件名里的原始 run 号；ds003523 每会话一个文件，记 1
        on = [e["onset"] for e in evs]
        if any(y < x for x, y in zip(on, on[1:])):
            raise ValueError(f"onsets not non-decreasing in {set_path}")  # 登记第 2 节：作业错误，不静默重排
        data = preprocess(set_path, picks)
        n = data.shape[1]
        dim = data.shape[0] * len(BANDS)  # 全会话无可用试次时仍能给出特征维数，让会话走到结构准入（v1.6）
        for j, e in enumerate(evs):
            s0 = int(np.round(e["onset"] * SFREQ))
            a, b = s0 + WIN[0], s0 + WIN[1]
            usable = (not e["bad"]) and e["cond"] in ("L", "H") and b <= n and a >= 0
            # run/pos_in_run/n_in_run/onset 供平衡诊断（登记 3.5）与回读断言（第 7 节）用，不进特征
            # src_id：事件表里的试次身份（ds003523 第几个 Stim Onset 行，ds004117 trial 列整数），回读断言据此独立重建
            trials.append({"cond": e["cond"], "usable": usable, "bad": e["bad"], "run": ri, "run_label": run_label,
                           "pos_in_run": j, "n_in_run": len(evs), "onset": e["onset"], "src_id": e["src_id"]})
            rows.append(band_logpower(data[:, a:b]) if usable else None)
    X = np.vstack([r if r is not None else np.full(dim, np.nan) for r in rows])
    return trials, X
