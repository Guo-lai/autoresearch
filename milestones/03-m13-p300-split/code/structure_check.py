"""M13 结构核对（不看分类结果）：各小型 P300 数据集前 2 名被试的会话/run 结构，
以及能否从闪烁时间间隔恢复「字符」边界（字符之间通常有长停顿）。
只输出结构：每 run 的闪烁数、目标比例、间隔分布、按长间隔切出的段数与每段闪烁数。"""
import json, sys
import numpy as np
import mne
import moabb.datasets as D

mne.set_log_level("ERROR")
NAMES = sys.argv[1].split(",") if len(sys.argv) > 1 else ["BNCI2014_008", "BNCI2014_009", "EPFLP300", "BI2013a"]
out = {}
for name in NAMES:
    ds = getattr(D, name)()
    res = {"n_subjects": len(ds.subject_list), "event_id": {k: int(v) for k, v in ds.event_id.items()}}
    for subj in ds.subject_list[:2]:
        try:
            data = ds.get_data([subj])[subj]
        except Exception as e:
            res[f"s{subj}"] = f"ERR {type(e).__name__}: {e}"
            continue
        sres = {}
        for sess, runs in data.items():
            for run, raw in runs.items():
                try:
                    ev = mne.find_events(raw, shortest_event=0, verbose=False)
                except Exception:
                    ev, _ = mne.events_from_annotations(raw, verbose=False)
                sf = raw.info["sfreq"]
                tgt = ds.event_id.get("Target")
                codes = set(ds.event_id.values())
                ev = ev[np.isin(ev[:, 2], list(codes))]
                if len(ev) < 2:
                    sres[f"{sess}/{run}"] = {"n_flash": int(len(ev))}
                    continue
                isi = np.diff(ev[:, 0]) / sf
                med = float(np.median(isi))
                gap = isi > max(3 * med, 1.0)
                seg_sizes = np.diff(np.r_[0, np.where(gap)[0] + 1, len(ev)]).tolist()
                sres[f"{sess}/{run}"] = {
                    "n_flash": int(len(ev)),
                    "frac_target": round(float(np.mean(ev[:, 2] == tgt)), 4),
                    "isi_median_s": round(med, 4),
                    "isi_p99_s": round(float(np.percentile(isi, 99)), 3),
                    "isi_max_s": round(float(isi.max()), 3),
                    "n_long_gaps": int(gap.sum()),
                    "segment_sizes": seg_sizes[:40],
                    "duration_s": round(raw.times[-1], 1),
                    "sfreq": sf,
                    "n_ch": len(raw.ch_names),
                }
        res[f"s{subj}"] = sres
    out[name] = res
    print(json.dumps({name: res}, ensure_ascii=False), flush=True)
json.dump(out, open(sys.argv[2] if len(sys.argv) > 2 else "structure_out.json", "w"), ensure_ascii=False, indent=1)
