"""M15 开发集工程预跑（登记第 9 节第 3 条）：只看工程检查，不看 AUC 与构造间差。

对开发预跑名单（SUBJECT_LISTS.json 的 dev_prerun）的每个会话：读 EEG → 特征 → 三构造 × 两种 CV × R 次重复。
记录：EEG 通道数、试次数、可用 L/H 数、窗口越界数、每段可抽数、k、结构是否合格、特征非有限值数、
是否跑完（任何作业错误的原文：缺类、类数不足、不收敛、决策值全同、AUC 非有限）、置换是否跑完、耗时与峰值内存。
AUC 数值在内存中算完即丢，不写盘、不打印。
用法：python prerun.py <ds003523 根目录> <ds004117 根目录> <输出 json>
"""
import csv
import json
import os
import resource
import sys
import time
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import constructions as K  # noqa: E402
import features as F  # noqa: E402


NON_EEG_003523 = ("VEOG", "EKG")  # ds003523 channels.tsv 的 type 列全为 n/a（登记 3.1 第 1 条）


def eeg_picks(ch_tsv):
    """ds004117：channels.tsv 中 type 为 EEG 的行，按文件行序（= .set 通道顺序）。"""
    with open(ch_tsv, newline="") as f:
        picks = [r["name"] for r in csv.DictReader(f, delimiter="\t") if r["type"].upper() == "EEG"]
    if not picks:
        raise ValueError(f"no EEG channels in {ch_tsv}")
    return picks


class ChannelSetError(ValueError):
    """ds003523 channels.tsv 的通道集合与冻结要求不符：输入层面的确定性问题（DEVIATIONS 第 2 条）。"""

    def __init__(self, msg, path, n_rows):
        super().__init__(msg)
        self.path, self.n_rows = str(path), n_rows


def picks_003523(ch_tsv):
    """ds003523：channels.tsv 全部行去掉 VEOG、EKG，按文件行序，必须恰为 63 个头皮导（参考 CPz 不在文件里）。"""
    with open(ch_tsv, newline="") as f:
        names = [r["name"] for r in csv.DictReader(f, delimiter="\t")]
    picks = [n for n in names if n not in NON_EEG_003523]
    if (len(picks) != 63 or len(set(names)) != len(names)
            or any(names.count(n) != 1 for n in NON_EEG_003523)):
        raise ChannelSetError(f"unexpected channel set in {ch_tsv}: {len(names)} rows", ch_tsv, len(names))
    return picks


def runs_003523(root, sub, ses):
    d = Path(root) / sub / ses / "eeg"
    stem = f"{sub}_{ses}_task-VisualWorkingMemory"
    picks = picks_003523(d / f"{stem}_channels.tsv")
    return [(str(d / f"{stem}_eeg.set"), F.events_003523(d / f"{stem}_events.tsv"), picks)]


def runs_004117(root, sub):
    d = Path(root) / sub / "ses-01" / "eeg"
    evs = sorted(d.glob(f"{sub}_ses-01_task-WorkingMemory_run-*_events.tsv"),
                 key=lambda p: int(p.name.split("run-")[1].split("_")[0]))
    out = []
    for ev in evs:
        stem = ev.name[: -len("_events.tsv")]
        out.append((str(d / f"{stem}_eeg.set"), F.events_004117(ev), eeg_picks(d / f"{stem}_channels.tsv")))
    return out


def check_session(ds, sub, ses, runs):
    t0 = time.time()
    rec = {"dataset": ds, "subject": sub, "session": ses, "n_runs": len(runs),
           "n_eeg_channels": sorted({len(r[2]) for r in runs})}
    trials, X = F.session_features(runs)
    rec["n_trials"] = len(trials)
    rec["n_usable"] = {c: sum(1 for t in trials if t["usable"] and t["cond"] == c) for c in ("L", "H")}
    rec["n_window_overrun"] = sum(1 for t in trials if (not t["bad"]) and t["cond"] in ("L", "H") and not t["usable"])
    rec["n_bad_trials"] = sum(1 for t in trials if t["bad"])
    rec["per_segment_LH"] = [[sum(1 for i in seg if trials[i]["usable"] and trials[i]["cond"] == c) for c in ("L", "H")]
                             for seg in K.segments(len(trials))]
    usable_rows = np.array([t["usable"] for t in trials])
    rec["feature_dim"] = int(X.shape[1])
    rec["n_nonfinite_usable"] = int((~np.isfinite(X[usable_rows])).sum())
    ok, why, k = K.structure_ok(trials)
    rec.update({"structure_ok": ok, "structure_reason": why, "k": k})
    if ok:
        try:
            K.session_aucs(trials, X, (ds, sub, ses))  # 结果丢弃：只关心能否跑完
            rec["aucs_completed"] = True
        except K.IntegrityError as e:
            rec["aucs_completed"] = False
            rec["aucs_error"] = str(e)
        try:
            K.session_perm(trials, X, (ds, sub, ses))
            rec["perm_completed"] = True
        except K.IntegrityError as e:
            rec["perm_completed"] = False
            rec["perm_error"] = str(e)
    rec["seconds"] = round(time.time() - t0, 1)
    rec["peak_rss_mb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    return rec


def main(root3523, root4117, out_path):
    lists = json.load(open(HERE / "SUBJECT_LISTS.json"))
    recs = []
    jobs = [("ds003523", s, ses) for s in lists["ds003523"]["dev_prerun"] for ses in ("ses-01", "ses-02", "ses-03")]
    jobs += [("ds004117", s, "ses-01") for s in lists["ds004117"]["dev_prerun"]]
    for ds, sub, ses in jobs:
        if ds == "ds003523":
            if not (Path(root3523) / sub / ses).exists():
                continue  # 开发集被试只有 1–2 次会话；不存在的会话不是错误
            runs = runs_003523(root3523, sub, ses)
        else:
            runs = runs_004117(root4117, sub)
        for p, _, _ in runs:
            if not Path(p).exists():
                raise FileNotFoundError(p)  # 作业错误，不能当作排除
        try:
            recs.append(check_session(ds, sub, ses, runs))
        except Exception as e:  # 记下原文继续下一个会话，汇总时整体判不合格
            recs.append({"dataset": ds, "subject": sub, "session": ses, "crashed": f"{type(e).__name__}: {e}"})
        print(json.dumps({k: v for k, v in recs[-1].items() if k not in ("per_segment_LH",)}, ensure_ascii=False),
              flush=True)
    summary = {
        "n_sessions": len(recs),
        "all_completed": all(r.get("aucs_completed") and r.get("perm_completed") for r in recs if r.get("structure_ok")),
        "any_crashed": any("crashed" in r for r in recs),
        "n_structure_failed": sum(1 for r in recs if r.get("structure_ok") is False),
        "ds003523_channels_63": all(r.get("n_eeg_channels") == [63] for r in recs if r["dataset"] == "ds003523"),
    }
    json.dump({"summary": summary, "sessions": recs}, open(out_path, "w"), indent=1, ensure_ascii=False)
    print("SUMMARY", json.dumps(summary), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:4])
