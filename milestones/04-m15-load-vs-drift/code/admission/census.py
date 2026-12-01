#!/usr/bin/env python3
"""Admission census for OpenNeuro ds003523 / ds004117 (metadata only).

Downloads ONLY small metadata files (README, dataset_description, participants,
*_events.tsv/json, *_eeg.json sidecars, channels/electrodes are not needed) and the
S3 object listing (keys + sizes). EEG signal files (.set/.fdt/...) are never fetched;
their sizes come from the listing only.

Usage: python3 census.py            (writes census_ds003523.json, census_ds004117.json)
"""
import json, os, re, time, random, urllib.request, urllib.parse, collections, math

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
BASE = "https://s3.amazonaws.com/openneuro.org"
SIGNAL_EXT = (".set", ".fdt", ".edf", ".bdf", ".vhdr", ".eeg", ".vmrk", ".fif", ".cnt", ".mat")
ALLOWED_SUFFIX = ("README", "CHANGES", "dataset_description.json", "participants.tsv",
                  "participants.json", "_events.tsv", "_events.json", "_scans.tsv",
                  "_sessions.tsv", "_channels.tsv", "_electrodes.tsv", "_eeg.json")
NPERM = 1000
random.seed(20261109)
os.makedirs(CACHE, exist_ok=True)
_last = [0.0]


def _get(url):
    wait = 0.25 - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                data = r.read()
            _last[0] = time.time()
            return data
        except Exception:
            if attempt == 2:
                raise
            time.sleep(2 * (attempt + 1))


def s3_list(ds):
    p = os.path.join(CACHE, f"{ds}_s3list.json")
    if os.path.exists(p):
        return [tuple(x) for x in json.load(open(p))]
    out, tok = [], None
    while True:
        q = {"list-type": "2", "prefix": ds + "/", "max-keys": "1000"}
        if tok:
            q["continuation-token"] = tok
        x = _get(BASE + "?" + urllib.parse.urlencode(q)).decode()
        out += [(k, int(s)) for k, s in re.findall(r"<Key>(.*?)</Key>.*?<Size>(\d+)</Size>", x)]
        m = re.search(r"<NextContinuationToken>(.*?)</NextContinuationToken>", x)
        if not m:
            break
        tok = m.group(1)
    json.dump(out, open(p, "w"))
    return out


def fetch(key):
    assert key.endswith(ALLOWED_SUFFIX), key
    assert not key.lower().endswith(SIGNAL_EXT), key
    p = os.path.join(CACHE, key.replace("/", "__"))
    if not os.path.exists(p):
        data = _get(BASE + "/" + urllib.parse.quote(key))
        open(p + ".tmp", "wb").write(data); os.replace(p + ".tmp", p)
    return open(p, encoding="utf-8", errors="replace").read()


def tsv(text):
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines:
        return []
    hdr = lines[0].split("\t")
    return [dict(zip(hdr, l.split("\t"))) for l in lines[1:]]


# ---------------- sequence statistics ----------------
def runs(seq):
    r, cur = [], 1
    for a, b in zip(seq, seq[1:]):
        if a == b:
            cur += 1
        else:
            r.append(cur); cur = 1
    if seq:
        r.append(cur)
    return r


def chi2_time(seq, nbins=4):
    """Chi-square of condition x position-bin (equal-size bins over trial order)."""
    n = len(seq); cats = sorted(set(seq))
    if n < nbins * 2 or len(cats) < 2:
        return 0.0
    tab = collections.defaultdict(int)
    for i, c in enumerate(seq):
        tab[(min(i * nbins // n, nbins - 1), c)] += 1
    rows = collections.Counter(min(i * nbins // n, nbins - 1) for i in range(n))
    cols = collections.Counter(seq)
    s = 0.0
    for b in range(nbins):
        for c in cats:
            e = rows[b] * cols[c] / n
            s += (tab[(b, c)] - e) ** 2 / e
    return s


def spearman_idx(vals):
    """Spearman rho between trial index and numeric value (ties -> average ranks)."""
    n = len(vals)
    if n < 3 or len(set(vals)) < 2:
        return 0.0
    order = sorted(range(n), key=lambda i: vals[i])
    rk = [0.0] * n; i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        for k in range(i, j + 1):
            rk[order[k]] = (i + j) / 2 + 1
        i = j + 1
    x = list(range(1, n + 1))
    mx, my = sum(x) / n, sum(rk) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(x, rk))
    vx = sum((a - mx) ** 2 for a in x); vy = sum((b - my) ** 2 for b in rk)
    return cov / math.sqrt(vx * vy)


def seq_stats(seq, numeric=None):
    """Interleaving stats vs. random permutation of the same labels."""
    if len(seq) < 2:
        return {"n_trials": len(seq)}
    r = runs(seq)
    obs = {"n_runs": len(r), "mean_run": sum(r) / len(r), "max_run": max(r),
           "chi2_quartile": chi2_time(seq)}
    num = [numeric[c] for c in seq] if numeric else None
    obs_rho = spearman_idx(num) if num else None
    perm = {k: [] for k in obs}; perm_rho = []
    # Spearman under permutation: the rank multiset is fixed, so rho is the
    # Pearson correlation of index with permuted ranks; precompute ranks once.
    n = len(seq); vary = bool(num) and len(set(num)) > 1
    if vary:
        order = sorted(range(n), key=lambda i: num[i]); rk = [0.0] * n; i = 0
        while i < n:
            j = i
            while j + 1 < n and num[order[j + 1]] == num[order[i]]:
                j += 1
            for k in range(i, j + 1):
                rk[order[k]] = (i + j) / 2 + 1
            i = j + 1
        my = sum(rk) / n; xc = [t - (n - 1) / 2 for t in range(n)]
        den = math.sqrt(sum(a * a for a in xc) * sum((b - my) ** 2 for b in rk))
    idx = list(range(n))
    for _ in range(NPERM):
        random.shuffle(idx)
        s = [seq[t] for t in idx]
        pr = runs(s)
        perm["n_runs"].append(len(pr)); perm["mean_run"].append(sum(pr) / len(pr))
        perm["max_run"].append(max(pr)); perm["chi2_quartile"].append(chi2_time(s))
        if vary:
            perm_rho.append(sum(a * (rk[t] - my) for a, t in zip(xc, idx)) / den)
        elif num:
            perm_rho.append(0.0)
    out = {"n_trials": len(seq), "counts": dict(collections.Counter(seq))}
    for k, v in obs.items():
        pv = perm[k]
        out[k] = round(v, 3)
        out[k + "_perm_mean"] = round(sum(pv) / len(pv), 3)
    # n_runs: too few runs => blocked (one-sided low). max_run: high. chi2: high.
    out["p_runs_too_few"] = round((1 + sum(v <= obs["n_runs"] for v in perm["n_runs"])) / (NPERM + 1), 4)
    out["p_maxrun_too_long"] = round((1 + sum(v >= obs["max_run"] for v in perm["max_run"])) / (NPERM + 1), 4)
    out["p_chi2_cond_x_quartile"] = round((1 + sum(v >= obs["chi2_quartile"] for v in perm["chi2_quartile"])) / (NPERM + 1), 4)
    if num:
        out["spearman_load_vs_trialidx"] = round(obs_rho, 3)
        out["p_spearman_2sided"] = round((1 + sum(abs(v) >= abs(obs_rho) for v in perm_rho)) / (NPERM + 1), 4)
    return out


def flag_seq(st, alpha=0.01):
    f = []
    if st.get("p_runs_too_few", 1) < alpha: f.append("too_few_runs(blocked?)")
    if st.get("p_maxrun_too_long", 1) < alpha: f.append("long_max_run")
    if st.get("p_chi2_cond_x_quartile", 1) < alpha: f.append("cond_x_time_chi2")
    if st.get("p_spearman_2sided", 1) < alpha: f.append("load_trend_with_time")
    return f


def sizes_by_dir(listing):
    eeg = collections.defaultdict(int)
    for k, s in listing:
        if k.lower().endswith(SIGNAL_EXT) and "/sub-" in k and "/eeg/" in k:
            eeg[k] += s
    return eeg


def date_keys(sidecar):
    try:
        j = json.loads(sidecar)
    except Exception:
        return {}
    return {k: v for k, v in j.items() if re.search(r"date|time|acq", k, re.I) and k != "RecordingDuration"}


# ---------------- ds003523 ----------------
def census_ds003523():
    ds = "ds003523"
    L = s3_list(ds)
    out = {"dataset": ds, "source": "S3 public bucket listing + small metadata files; GraphQL returned HTTP 405 from container",
           "signal_files_downloaded": 0}
    readme = fetch(f"{ds}/README")
    i = readme.find("DATA NEVER PUBLISHED")
    out["readme_never_published_context"] = readme[max(0, i - 120): i + 260]
    out["readme_full"] = readme
    out["scans_or_sessions_tsv_present"] = [k for k, _ in L if k.endswith(("_scans.tsv", "_sessions.tsv"))]
    out["xls_in_code_folder"] = [k for k, _ in L if re.search(r"\.xlsx?$", k, re.I)]
    part = tsv(fetch(f"{ds}/participants.tsv"))
    out["participants_json"] = json.loads(fetch(f"{ds}/participants.json"))
    gmap = {"0": "mTBI(per participants.json Levels zero)", "1": "Control(per participants.json Levels one)"}
    pinfo = {p["participant_id"]: p for p in part}
    dup = collections.Counter(p["Original_ID"] for p in part)
    out["duplicate_Original_ID"] = {k: [p["participant_id"] for p in part if p["Original_ID"] == k] for k, v in dup.items() if v > 1}

    eegsz = sizes_by_dir(L)
    sess = collections.defaultdict(dict)
    for k, s in eegsz.items():
        m = re.search(r"/(sub-\d+)/(ses-\d+)/eeg/", k)
        d = sess[m.group(1)].setdefault(m.group(2), {"eeg_files": {}, "eeg_bytes": 0})
        d["eeg_files"][k.rsplit("/", 1)[1]] = s
        d["eeg_bytes"] += s
    ev_keys = [k for k, _ in L if k.endswith("_events.tsv") and "/sub-" in k]
    js_keys = [k for k, _ in L if k.endswith("_eeg.json") and "/sub-" in k]

    STIM = {"Stim Onset: 3 Red": "3R", "Stim Onset: 3 Red + 2 yellow": "3R+2Y", "Stim Onset: 5 Red": "5R"}
    NUM = {"3R": 3, "3R+2Y": 3, "5R": 5}  # memory load (items to hold); distractor separate
    all_trialtypes = collections.Counter()
    for k in sorted(ev_keys):
        m = re.search(r"/(sub-\d+)/(ses-\d+)/eeg/", k)
        sub, ses = m.group(1), m.group(2)
        d = sess[sub].setdefault(ses, {"eeg_files": {}, "eeg_bytes": 0})
        rows = tsv(fetch(k))
        tt = [r.get("trial_type", "") for r in rows]
        all_trialtypes.update(tt)
        cond = []; onsets = []
        for r in rows:
            t = r.get("trial_type", "")
            if t.startswith("Stim Onset"):
                cond.append(STIM.get(t, "UNK:" + t)); onsets.append(float(r["onset"]))
        d["n_boundary"] = tt.count("STATUS") + sum(1 for r in rows if r.get("value") == "boundary")
        d["recording_span_s"] = round(float(rows[-1]["onset"]) - float(rows[0]["onset"]), 1) if rows else None
        gaps = [b - a for a, b in zip(onsets, onsets[1:])]
        big = [i + 1 for i, g in enumerate(gaps) if g > 30]
        d["long_gaps_gt30s_at_trial"] = big
        d["median_ITI_s"] = round(sorted(gaps)[len(gaps) // 2], 2) if gaps else None
        d["seq"] = seq_stats(cond, NUM)
        d["seq_flags"] = flag_seq(d["seq"])
        # load-only (3 vs 5 items, ignoring distractor)
        d["seq_load_only"] = seq_stats(["L3" if c in ("3R", "3R+2Y") else "L5" for c in cond], {"L3": 3, "L5": 5})
        d["seq_load_only_flags"] = flag_seq(d["seq_load_only"])
        if big:
            segs = []; prev = 0
            for b in big + [len(cond)]:
                segs.append(dict(collections.Counter(cond[prev:b]))); prev = b
            d["segments_by_long_gap"] = segs
        resp = collections.Counter(t for t in tt if t.startswith("Response"))
        d["response_counts"] = dict(resp)
        # probe x response crosstab
        xt = collections.Counter(); probe = None
        for t in tt:
            if t.startswith("Question Mark Probe"):
                probe = t.split(":", 1)[1].strip().strip('"')
            elif t.startswith("Response") and probe:
                xt[f"{probe}->{t.split(':',1)[1].strip()}"] += 1; probe = None
        d["probe_x_response"] = dict(xt)
        d["mind_wandering"] = {t: tt.count(t) for t in set(tt) if t.startswith("Mind Wandering")}
    for k in sorted(js_keys):
        m = re.search(r"/(sub-\d+)/(ses-\d+)/eeg/", k)
        sj = fetch(k)
        d = sess[m.group(1)].setdefault(m.group(2), {"eeg_files": {}, "eeg_bytes": 0})
        d["sidecar_date_fields"] = date_keys(sj)
        try:
            d["RecordingDuration_s"] = json.loads(sj).get("RecordingDuration")
        except Exception:
            pass
    out["all_trial_types"] = dict(all_trialtypes)

    subjects = {}
    for sub in sorted(set(pinfo) | set(sess)):
        p = pinfo.get(sub, {})
        subjects[sub] = {"Original_ID": p.get("Original_ID"), "Group_raw": p.get("Group"),
                         "Group": gmap.get(p.get("Group"), p.get("Group")), "age": p.get("age"), "sex": p.get("sex"),
                         "sessions": dict(sorted(sess.get(sub, {}).items()))}
    out["subjects"] = subjects

    # summaries
    nses = collections.Counter(len(v["sessions"]) for v in subjects.values())
    seslab = collections.Counter(tuple(sorted(v["sessions"])) for v in subjects.values())
    out["n_participants_tsv"] = len(part)
    out["n_subjects_with_any_session"] = sum(1 for v in subjects.values() if v["sessions"])
    out["n_sessions_per_subject_distribution"] = {str(k): v for k, v in sorted(nses.items())}
    out["session_label_patterns"] = {"+".join(k) or "none": v for k, v in seslab.most_common()}
    out["by_group_nsessions"] = {}
    for sub, v in subjects.items():
        g = out["by_group_nsessions"].setdefault(str(v["Group_raw"]), collections.Counter())
        g[str(len(v["sessions"]))] += 1
    out["by_group_nsessions"] = {g: dict(c) for g, c in out["by_group_nsessions"].items()}
    out["sessions_missing_eeg"] = [f"{s}/{ss}" for s, v in subjects.items() for ss, d in v["sessions"].items() if d["eeg_bytes"] == 0]
    out["sessions_missing_events"] = [f"{s}/{ss}" for s, v in subjects.items() for ss, d in v["sessions"].items() if "seq" not in d]
    out["any_sidecar_date_field"] = sorted({k for v in subjects.values() for d in v["sessions"].values() for k in d.get("sidecar_date_fields", {})})

    allses = [(s, ss, d) for s, v in subjects.items() for ss, d in v["sessions"].items() if "seq" in d]
    out["n_sessions_with_events"] = len(allses)
    out["seq_flagged_sessions"] = {f"{s}/{ss}": d["seq_flags"] for s, ss, d in allses if d["seq_flags"]}
    out["seq_load_only_flagged_sessions"] = {f"{s}/{ss}": d["seq_load_only_flags"] for s, ss, d in allses if d["seq_load_only_flags"]}
    mr = [d["seq"]["mean_run"] for _, _, d in allses]; mrp = [d["seq"]["mean_run_perm_mean"] for _, _, d in allses]
    mx = [d["seq"]["max_run"] for _, _, d in allses]
    out["seq_summary"] = {"mean_run_median": sorted(mr)[len(mr) // 2], "mean_run_perm_median": sorted(mrp)[len(mrp) // 2],
                          "max_run_range": [min(mx), max(mx)],
                          "n_trials_range": [min(d["seq"]["n_trials"] for _, _, d in allses), max(d["seq"]["n_trials"] for _, _, d in allses)],
                          "n_p_runs_lt_0.05": sum(d["seq"]["p_runs_too_few"] < .05 for _, _, d in allses),
                          "n_p_chi2_lt_0.05": sum(d["seq"]["p_chi2_cond_x_quartile"] < .05 for _, _, d in allses),
                          "n_p_spearman_lt_0.05": sum(d["seq"]["p_spearman_2sided"] < .05 for _, _, d in allses),
                          "n_sessions_with_long_gaps": sum(bool(d["long_gaps_gt30s_at_trial"]) for _, _, d in allses),
                          "condition_counts_patterns": dict(collections.Counter(json.dumps(dict(sorted(d["seq"]["counts"].items()))) for _, _, d in allses).most_common(8))}
    # response label audit
    resp_total = collections.Counter(); xt_total = collections.Counter(); per = {}
    for s, ss, d in allses:
        resp_total.update(d["response_counts"]); xt_total.update(d["probe_x_response"])
        c = d["response_counts"].get("Response: Correct", 0); ic = d["response_counts"].get("Response: Inorrect", 0)
        per[f"{s}/{ss}"] = round(c / (c + ic), 3) if c + ic else None
    vals = sorted(v for v in per.values() if v is not None)
    out["response_audit"] = {"total_counts": dict(resp_total), "probe_x_response_total": dict(xt_total),
                             "frac_correct_label_per_session": {"min": vals[0], "q25": vals[len(vals) // 4], "median": vals[len(vals) // 2],
                                                                 "q75": vals[3 * len(vals) // 4], "max": vals[-1],
                                                                 "n_sessions_lt_0.5": sum(v < .5 for v in vals), "n": len(vals)},
                             "per_session_frac_correct_label": per}
    # volumes
    tot = sum(d["eeg_bytes"] for v in subjects.values() for d in v["sessions"].values())
    full = [s for s, v in subjects.items() if len([1 for d in v["sessions"].values() if d["eeg_bytes"] > 0]) >= 3]
    fb = lambda subs: sum(d["eeg_bytes"] for s in subs for d in subjects[s]["sessions"].values())
    out["volume"] = {"total_eeg_bytes": tot, "n_subjects_3sessions": len(full), "subjects_3sessions": full,
                     "bytes_3sessions_all": fb(full), "bytes_3sessions_first10": fb(full[:10]),
                     "bytes_3sessions_first20": fb(full[:20]),
                     "group_of_3session_subjects": dict(collections.Counter(subjects[s]["Group_raw"] for s in full))}
    return out


# ---------------- ds004117 ----------------
def census_ds004117():
    ds = "ds004117"
    L = s3_list(ds)
    out = {"dataset": ds, "source": "S3 public bucket listing + small metadata files", "signal_files_downloaded": 0}
    out["readme_full"] = fetch(f"{ds}/README")
    out["scans_or_sessions_tsv_present"] = [k for k, _ in L if k.endswith(("_scans.tsv", "_sessions.tsv"))]
    part = tsv(fetch(f"{ds}/participants.tsv"))
    pinfo = {p["participant_id"]: p for p in part}
    eegsz = sizes_by_dir(L)
    runsd = collections.defaultdict(dict)
    for k, s in eegsz.items():
        m = re.search(r"/(sub-\d+)/(ses-\d+)/eeg/.*_(run-\d+)_", k)
        d = runsd[m.group(1)].setdefault(m.group(3), {"ses": m.group(2), "eeg_files": {}, "eeg_bytes": 0})
        d["eeg_files"][k.rsplit("/", 1)[1]] = s; d["eeg_bytes"] += s
    NUM = {"3": 3, "5": 5, "7": 7}
    subj_seq = collections.defaultdict(list)
    for k in sorted(kk for kk, _ in L if kk.endswith("_events.tsv") and "/sub-" in kk):
        m = re.search(r"/(sub-\d+)/(ses-\d+)/eeg/.*_(run-\d+)_", k)
        sub, run = m.group(1), m.group(3)
        d = runsd[sub].setdefault(run, {"ses": m.group(2), "eeg_files": {}, "eeg_bytes": 0})
        rows = tsv(fetch(k))
        trials = collections.OrderedDict(); bad = set()
        roles = collections.Counter(r.get("task_role") for r in rows)
        for r in rows:
            t = r.get("trial")
            if t in (None, "n/a", ""):
                continue
            if r.get("task_role") == "bad_trial":
                bad.add(t)
            trials.setdefault(t, r.get("memory_cond"))
        cond = [c for t, c in trials.items() if t not in bad and c not in (None, "n/a")]
        # sub-003 run-3 has a stray pre-trial click logged as trial 0 / memory_cond 0: keep a record, drop from sequence
        d["nonstandard_cond"] = {t: c for t, c in trials.items() if c not in NUM and c not in (None, "n/a")}
        cond = [c for c in cond if c in NUM]
        d["n_trials_listed"] = len(trials); d["n_bad_trials"] = len(bad)
        d["trial_ids_first_last"] = [list(trials)[0], list(trials)[-1]] if trials else None
        d["task_role_counts"] = dict(roles)
        d["feedback"] = {k2: roles.get(k2, 0) for k2 in ("feedback_correct", "feedback_incorrect")}
        d["seq"] = seq_stats(cond, NUM); d["seq_flags"] = flag_seq(d["seq"])
        subj_seq[sub] += cond
    for k in sorted(kk for kk, _ in L if kk.endswith("_eeg.json") and "/sub-" in kk):
        m = re.search(r"/(sub-\d+)/(ses-\d+)/eeg/.*_(run-\d+)_", k)
        sj = fetch(k)
        d = runsd[m.group(1)].setdefault(m.group(3), {"ses": m.group(2), "eeg_files": {}, "eeg_bytes": 0})
        d["sidecar_date_fields"] = date_keys(sj)
        j = json.loads(sj); d["SamplingFrequency"] = j.get("SamplingFrequency"); d["RecordingDuration_s"] = j.get("RecordingDuration")
    subjects = {}
    for sub in sorted(set(pinfo) | set(runsd)):
        r = dict(sorted(runsd.get(sub, {}).items()))
        subjects[sub] = {"age": pinfo.get(sub, {}).get("age"), "sex": pinfo.get(sub, {}).get("sex"),
                         "sessions": sorted({v["ses"] for v in r.values()}), "runs": r,
                         "seq_all_runs_concat": seq_stats(subj_seq[sub], NUM) if subj_seq[sub] else None}
        if subjects[sub]["seq_all_runs_concat"]:
            subjects[sub]["seq_all_runs_concat_flags"] = flag_seq(subjects[sub]["seq_all_runs_concat"])
    out["subjects"] = subjects
    out["n_participants_tsv"] = len(part)
    out["participant_ids_missing_in_sequence"] = [f"sub-{i:03d}" for i in range(1, 25) if f"sub-{i:03d}" not in subjects]
    out["n_runs_per_subject_distribution"] = dict(collections.Counter(str(len(v["runs"])) for v in subjects.values()))
    out["sessions_seen"] = sorted({s for v in subjects.values() for s in v["sessions"]})
    out["any_sidecar_date_field"] = sorted({k for v in subjects.values() for d in v["runs"].values() for k in d.get("sidecar_date_fields", {})})
    out["sampling_rates"] = dict(collections.Counter(str(d.get("SamplingFrequency")) for v in subjects.values() for d in v["runs"].values()))
    allr = [(s, r, d) for s, v in subjects.items() for r, d in v["runs"].items() if "seq" in d]
    out["seq_flagged_runs"] = {f"{s}/{r}": d["seq_flags"] for s, r, d in allr if d["seq_flags"]}
    out["seq_flagged_subjects_concat"] = {s: v["seq_all_runs_concat_flags"] for s, v in subjects.items() if v.get("seq_all_runs_concat_flags")}
    mr = [d["seq"]["mean_run"] for _, _, d in allr if "mean_run" in d["seq"]]
    mrp = [d["seq"]["mean_run_perm_mean"] for _, _, d in allr if "mean_run" in d["seq"]]
    out["seq_summary"] = {"n_runs_with_events": len(allr), "mean_run_median": sorted(mr)[len(mr) // 2],
                          "mean_run_perm_median": sorted(mrp)[len(mrp) // 2],
                          "max_run_range": [min(d["seq"]["max_run"] for _, _, d in allr), max(d["seq"]["max_run"] for _, _, d in allr)],
                          "trials_per_run_range": [min(d["seq"]["n_trials"] for _, _, d in allr), max(d["seq"]["n_trials"] for _, _, d in allr)],
                          "n_p_runs_lt_0.05": sum(d["seq"].get("p_runs_too_few", 1) < .05 for _, _, d in allr),
                          "n_p_chi2_lt_0.05": sum(d["seq"].get("p_chi2_cond_x_quartile", 1) < .05 for _, _, d in allr),
                          "n_p_spearman_lt_0.05": sum(d["seq"].get("p_spearman_2sided", 1) < .05 for _, _, d in allr),
                          "total_bad_trials": sum(d["n_bad_trials"] for _, _, d in allr),
                          "feedback_total": dict(sum((collections.Counter(d["feedback"]) for _, _, d in allr), collections.Counter())),
                          "cond_count_total": dict(sum((collections.Counter(d["seq"]["counts"]) for _, _, d in allr), collections.Counter()))}
    tot = sum(d["eeg_bytes"] for v in subjects.values() for d in v["runs"].values())
    ge3 = [s for s, v in subjects.items() if len([1 for d in v["runs"].values() if d["eeg_bytes"] > 0]) >= 3]
    fb = lambda subs: sum(d["eeg_bytes"] for s in subs for d in subjects[s]["runs"].values())
    out["volume"] = {"total_eeg_bytes": tot, "n_subjects_ge3runs": len(ge3), "subjects_ge3runs": ge3,
                     "bytes_ge3runs_all": fb(ge3), "bytes_ge3runs_first10": fb(ge3[:10]), "bytes_ge3runs_first20": fb(ge3[:20])}
    return out


if __name__ == "__main__":
    for name, fn in (("ds003523", census_ds003523), ("ds004117", census_ds004117)):
        res = fn()
        json.dump(res, open(os.path.join(HERE, f"census_{name}.json"), "w"), indent=1, ensure_ascii=False)
        print(name, "done")
