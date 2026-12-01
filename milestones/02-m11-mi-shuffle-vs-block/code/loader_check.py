"""Pre-freeze structural check for the BNCI loaders vs the independent M10 inventory. No scoring.

Checks per subject: number and names of sessions; per session labels, blocks, finiteness, epoch shape; for BNCI2014_004
also the cue sample of every trial against the inventory's raw GDF event positions (reports the constant offset).
python3 loader_check.py  -> one JSON line per subject, exit 1 on any mismatch
"""
import sys, json
import numpy as np
import audit as A
import stats as S

A.no_network()
inv = S.inventory()
raw_inv = {}
for l in open(S.INVENTORY):
    if l.startswith('{"kind": "run"'):
        r = json.loads(l)
        if r["dataset"] == "BNCI2014_004":
            raw_inv.setdefault((int(r["subject"]), r["session"]), []).append((int(r["run"]), r["samples"], r["labels"]))
bad = 0
for ds in ("bnci1", "bnci4"):
    for s in S.BNCI_SUBJECTS:
        sess, info = A.load_bnci4(s) if ds == "bnci4" else A.load_moabb(ds, s)
        ref = inv[(ds, s)]
        names_ok = [x["name"] for x in sess] == S.EXPECT[ds]["names"] and len(ref) == len(sess)
        bad += int(not names_ok)
        rows = []
        for si, x in enumerate(sess):
            lab_ok = x["y"].astype(int).tolist() == [v for b in ref[si] for v in b]
            blk_ok = x["block"].astype(int).tolist() == [i for i, b in enumerate(ref[si]) for _ in b]
            fin = bool(np.all(np.isfinite(x["X"])))
            want_t = 1001 if ds == "bnci1" else 1126
            shape_ok = x["X"].shape[2] == want_t
            row = dict(session=x["name"], n=int(len(x["y"])), k=int(len(np.unique(x["block"]))), labels_match=lab_ok,
                       blocks_match=blk_ok, finite=fin, shape=list(x["X"].shape), shape_ok=shape_ok)
            ok = lab_ok and blk_ok and fin and shape_ok
            if ds == "bnci4":
                rr = sorted(raw_inv[(s, f"{si + 1:02d}")])
                inv_samples = [smp for _, ss, ll in rr for smp, lb in zip(ss, ll) if lb in (1, 2)]
                off = sorted(int(v) for v in set(np.array(x["cue_samples"]) - np.array(inv_samples))) if len(inv_samples) == len(x["cue_samples"]) else None
                row["cue_offset_vs_inventory"] = off
                ok = ok and off is not None and len(off) == 1
            rows.append(row)
            bad += int(not ok)
        print(json.dumps(dict(ds=ds, subject=s, sfreq=info["sfreq"], names_ok=names_ok, sessions=rows)), flush=True)
print("MISMATCHES", bad)
sys.exit(1 if bad else 0)
