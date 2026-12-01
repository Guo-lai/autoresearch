"""M11 / A3 statistics (PREREGISTRATION.md is authoritative).

python stats.py                 -> formal: check FROZEN.json hashes, completeness, then write stats.json
python stats.py --prerun DIR    -> engineering flags only for dev-set results (Lee 1-4, all required); prints no scores
python stats.py --unfrozen DIR  -> formal logic on DIR without the hash check (tests only; output marked)
"""
import sys, json, hashlib, math
from pathlib import Path
import numpy as np
from scipy import stats as st

HERE = Path(__file__).resolve().parent
INVENTORY = HERE.parent / "m10-candidates" / "a3_structure_out.txt"
PIPELINES = ("CSP+LDA", "TS+LR")
CONF_SUBJECTS = list(range(5, 55))          # Lee2019 confirmatory (1-4 = dev set, never analysed here)
DEV_SUBJECTS = [1, 2, 3, 4]
BNCI_SUBJECTS = list(range(1, 10))
PARAMS = dict(SEED=20261107, N_SHUF=10, N_CTRL=20, FMIN=8.0, FMAX=32.0, PIPELINES=list(PIPELINES), BNCI4_WIN=[0.0, 4.5])
EXPECT = {"lee": dict(n_sessions=2, n=100, k=5, names=["1", "2"]),
          "bnci1": dict(n_sessions=2, n=144, k=6, names=["0train", "1test"]),
          "bnci4": dict(n_sessions=5, names=["01T", "02T", "03T", "04E", "05E"])}
EQ = 0.02            # equivalence / non-negligibility bound in AUC units
ALPHA = 0.05
B = 10000
BOOT_SEED = 20261107
TOL = 1e-9


class Incomplete(Exception):
    pass


# ---------------------------------------------------------------- inventory (independent reader, M10)
def inventory():
    """Expected per-block label lists per (ds, subject), sessions in recording order, from a3_structure_out.txt."""
    runs = [json.loads(l) for l in open(INVENTORY) if l.startswith('{"kind": "run"')]
    inv = {}
    for r in runs:
        ds = {"Lee2019_MI": "lee", "BNCI2014_001": "bnci1", "BNCI2014_004": "bnci4"}.get(r["dataset"])
        if ds is None or (ds == "lee" and r["run"] != "train"):
            continue
        if ds == "lee":
            lab = [{1: 1, 2: 0}[v] for v in r["labels"]]          # Lee y_dec: 1 = right, 2 = left
        else:
            lab = [v - 1 for v in r["labels"] if v in (1, 2)]      # BNCI: 1 = left, 2 = right
        if not lab:
            continue
        key = (ds, int(r["subject"]), r["session"])
        if ds == "lee":                                              # one physical run; registered blocks = 5 x 20
            if len(lab) != 100:
                raise Incomplete(f"inventory Lee s{r['subject']} {r['session']}: {len(lab)} trials")
            for i in range(5):
                inv.setdefault(key, []).append((i, lab[i * 20:(i + 1) * 20]))
            continue
        inv.setdefault(key, []).append((int(r["run"]), lab))
    sess_key = {"T": "0", "E": "1"}                                 # BNCI2014_001: T (0train) before E (1test)
    out = {}
    for (ds, s, sess), blocks in inv.items():
        out.setdefault((ds, s), []).append((sess_key.get(sess, sess), [b for _, b in sorted(blocks)]))
    return {k: [b for _, b in sorted(v)] for k, v in out.items()}


# ---------------------------------------------------------------- completeness
def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def unit(x):
    return finite(x) and 0.0 <= x <= 1.0


def n_ctrl(k):
    return min(PARAMS["N_CTRL"], 2 ** (k - 1))


def check_arm(arm, y, k, tag, kind, blocks=None):
    """kind: 'shuffled' | 'matched' | 'block'. Verifies fold records and recomputes the aggregate."""
    folds = arm.get("folds")
    if arm.get("n_folds") != k or not isinstance(folds, list) or len(folds) != k or arm.get("n_undefined_folds") != 0:
        raise Incomplete(f"{tag} {kind}: fold count / undefined folds")
    seen = []
    for f in folds:
        idx = f.get("test_idx")
        if not isinstance(idx, list) or f.get("n_test") != len(idx) or not f.get("finite_scores"):
            raise Incomplete(f"{tag} {kind}: fold record")
        pos = int(sum(y[i] for i in idx))
        if f.get("n_test_pos") != pos or not (1 <= pos <= len(idx) - 1):
            raise Incomplete(f"{tag} {kind}: fold class counts")
        if not (unit(f.get("auc")) and unit(f.get("ba"))):
            raise Incomplete(f"{tag} {kind}: fold metric not finite in [0,1]")
        seen += idx
    if sorted(seen) != list(range(len(y))):
        raise Incomplete(f"{tag} {kind}: test folds do not partition the session")
    for m in ("auc", "ba"):
        if not unit(arm.get(m)) or abs(arm[m] - float(np.mean([f[m] for f in folds]))) > TOL:
            raise Incomplete(f"{tag} {kind}: aggregate {m} inconsistent with folds")
    if kind == "block":
        if [f["test_idx"] for f in folds] != blocks:
            raise Incomplete(f"{tag} block: folds differ from registered blocks")
    elif kind == "matched":
        want = sorted((len(b), int(sum(y[i] for i in b))) for b in blocks)
        if sorted((f["n_test"], f["n_test_pos"]) for f in folds) != want:
            raise Incomplete(f"{tag} matched: fold class counts differ from blocks")
    else:
        npos = int(sum(y)); n = len(y)
        if any(abs(f["n_test_pos"] - npos / k) >= 1 or abs(f["n_test"] - n / k) >= 1 for f in folds):
            raise Incomplete(f"{tag} shuffled: folds not stratified")


def check_ctrl(x, tag, k):
    for arm in (x.get("shuffled"), x.get("block")):
        if not isinstance(arm, dict) or not unit(arm.get("auc")) or arm.get("n_folds") != k:
            raise Incomplete(f"{tag}: control non-finite or wrong fold count")


def check_result(rep, ds, subj, code_sha, inv):
    """Raise Incomplete unless rep is a complete, registered-parameter result for (ds, subj)."""
    if rep.get("dataset") != ds or rep.get("subject") != subj:
        raise Incomplete(f"{ds} s{subj}: identity mismatch")
    if code_sha is not None and rep.get("code_sha256") != code_sha:
        raise Incomplete(f"{ds} s{subj}: code sha {rep.get('code_sha256')} != frozen")
    if rep.get("params") != PARAMS:
        raise Incomplete(f"{ds} s{subj}: params differ from registration")
    ex = EXPECT[ds]
    ss = rep.get("sessions", [])
    if len(ss) != ex["n_sessions"] or [s.get("name") for s in ss] != ex["names"]:
        raise Incomplete(f"{ds} s{subj}: sessions {[s.get('name') for s in ss]}")
    ref = inv.get((ds, subj))
    if ref is None or len(ref) != len(ss):
        raise Incomplete(f"{ds} s{subj}: no matching inventory entry")
    for si, s in enumerate(ss):
        tag = f"{ds} s{subj} sess{si}"
        rb = ref[si]
        if "n" in ex and (s.get("n") != ex["n"] or s.get("k") != ex["k"]):
            raise Incomplete(f"{tag}: n={s.get('n')} k={s.get('k')}")
        if s.get("labels") != [v for b in rb for v in b] or s.get("n") != len(s["labels"]):
            raise Incomplete(f"{tag}: label sequence differs from inventory")
        if s.get("block") != [i for i, b in enumerate(rb) for _ in b] or s.get("k") != len(rb):
            raise Incomplete(f"{tag}: block structure differs from inventory")
        y = s["labels"]; k = s["k"]
        blocks, start = [], 0
        for b in rb:
            blocks.append(list(range(start, start + len(b)))); start += len(b)
        for p in PIPELINES:
            r = s.get("pipelines", {}).get(p)
            if r is None:
                raise Incomplete(f"{tag}: pipeline {p} missing")
            for kind, off in (("shuffled", 0), ("matched", 3000)):
                arms = r.get(kind, [])
                if len(arms) != PARAMS["N_SHUF"] or [a.get("seed") for a in arms] != [PARAMS["SEED"] + off + i for i in range(PARAMS["N_SHUF"])]:
                    raise Incomplete(f"{tag} {p}: {kind} repeats/seeds")
                for a in arms:
                    check_arm(a, y, k, f"{tag} {p}", kind, blocks)
            check_arm(r.get("block", {}), y, k, f"{tag} {p}", "block", blocks)
            ns = r.get("nseg", [])
            cfgs = [tuple(x.get("config", ())) for x in ns]
            if (len(ns) != n_ctrl(k) or len(set(cfgs)) != len(cfgs) or [x.get("rep") for x in ns] != list(range(len(ns)))
                    or any(len(c) != k or c[0] != 0 or any(v not in (0, 1) or isinstance(v, bool) for v in c) for c in cfgs)):
                raise Incomplete(f"{tag} {p}: nseg configurations")
            if 2 ** (k - 1) <= PARAMS["N_CTRL"] and set(cfgs) != {(0,) + tuple((c >> i) & 1 for i in range(k - 1)) for c in range(2 ** (k - 1))}:
                raise Incomplete(f"{tag} {p}: nseg not the full enumeration")
            npm = r.get("nperm", [])
            if len(npm) != PARAMS["N_CTRL"] or [x.get("rep") for x in npm] != list(range(PARAMS["N_CTRL"])):
                raise Incomplete(f"{tag} {p}: nperm reps")
            for x in ns + npm:
                check_ctrl(x, f"{tag} {p}", k)


def load_all(rdir, ds, subjects, code_sha, inv):
    out = {}
    for s in subjects:
        f = rdir / f"{ds}_s{s}.json"
        if not f.exists():
            raise Incomplete(f"missing {f.name}")
        rep = json.loads(f.read_text())
        check_result(rep, ds, s, code_sha, inv)
        out[s] = rep
    return out


# ---------------------------------------------------------------- per-subject quantities
def session_values(s, p):
    r = s["pipelines"][p]
    R = float(np.mean([x["auc"] for x in r["shuffled"]])); Rba = float(np.mean([x["ba"] for x in r["shuffled"]]))
    M = float(np.mean([x["auc"] for x in r["matched"]])); Mba = float(np.mean([x["ba"] for x in r["matched"]]))
    K = r["block"]["auc"]; Kba = r["block"]["ba"]; F = r["block"]["folds"][-1]["auc"]
    return dict(d_auc=R - K, d_ba=Rba - Kba, d_strat=R - M, d_time=M - K, d_strat_ba=Rba - Mba, d_time_ba=Mba - Kba,
                d_fwd=R - F,
                R=R, M=M, K=K, F=F,
                nseg_shuf=float(np.mean([x["shuffled"]["auc"] for x in r["nseg"]])),
                nseg_block=float(np.mean([x["block"]["auc"] for x in r["nseg"]])),
                nperm_shuf=float(np.mean([x["shuffled"]["auc"] for x in r["nperm"]])),
                nperm_block=float(np.mean([x["block"]["auc"] for x in r["nperm"]])))


def subj_values(rep, p, sessions=None):
    rows = [session_values(s, p) for i, s in enumerate(rep["sessions"]) if sessions is None or i in sessions]
    return {k: float(np.mean([r[k] for r in rows])) for k in rows[0]}


def bca(x):
    x = np.asarray(x, float)
    if len(x) < 3 or np.var(x) == 0:
        return [float("nan"), float("nan")]
    r = st.bootstrap((x,), np.mean, n_resamples=B, method="BCa", confidence_level=0.95,
                     random_state=np.random.default_rng(BOOT_SEED))
    return [float(r.confidence_interval.low), float(r.confidence_interval.high)]


def holm(ps):
    order = np.argsort(ps); adj = [0.0] * len(ps); run = 0.0
    for i, j in enumerate(order):
        run = max(run, min(1.0, (len(ps) - i) * ps[j]))
        adj[j] = run
    return adj


def confirm(values):
    """values: {pipeline: subject-level d_auc}. Parametric t throughout; three Holm(2) families: H (two-sided,
    Delta=0), TOST (+-EQ), SUP (one-sided, Delta>EQ). BCa is descriptive only."""
    res = {}
    for p, x in values.items():
        x = np.asarray(x, float); n = len(x); m = float(x.mean()); sd = float(x.std(ddof=1)) if n > 1 else float("nan")
        se = sd / math.sqrt(n) if n > 1 else float("nan")
        ok = n >= 3 and finite(se) and se > 0
        p_two = float(2 * st.t.sf(abs(m / se), n - 1)) if ok else float("nan")
        p_lo = float(st.t.sf((m + EQ) / se, n - 1)) if ok else float("nan")     # H0: mean <= -EQ
        p_hi = float(st.t.cdf((m - EQ) / se, n - 1)) if ok else float("nan")    # H0: mean >= +EQ
        p_sup = float(st.t.sf((m - EQ) / se, n - 1)) if ok else float("nan")    # H0: mean <= +EQ
        tq = st.t.ppf(0.95, n - 1) if ok else float("nan")
        res[p] = dict(n=n, mean=m, sd=sd, p=p_two, p_tost=max(p_lo, p_hi) if ok else float("nan"), p_sup=p_sup,
                      ci90_t=[m - tq * se, m + tq * se] if ok else [float("nan")] * 2, ci95_bca=bca(x),
                      n_positive=int((x > 0).sum()))
    keys = list(values)
    valid = all(finite(res[p][q]) for p in keys for q in ("p", "p_tost", "p_sup"))
    adj = {q: holm([res[p][q] for p in keys]) if valid else [float("nan")] * len(keys) for q in ("p", "p_tost", "p_sup")}
    for i, p in enumerate(keys):
        r = res[p]
        r.update(p_holm=adj["p"][i], p_tost_holm=adj["p_tost"][i], p_sup_holm=adj["p_sup"][i], valid=valid)
        if not valid:
            r["outcome"] = "invalid"; continue
        sig, eq, sup = r["p_holm"] < ALPHA, r["p_tost_holm"] < ALPHA, r["p_sup_holm"] < ALPHA
        if sig and r["mean"] > 0 and sup:
            r["outcome"] = "A inflated, exceeds +0.02"
        elif sig and r["mean"] > 0 and eq:
            r["outcome"] = "B+ inflated, within +-0.02"
        elif sig and r["mean"] > 0:
            r["outcome"] = "C inflated, size undetermined"
        elif sig and r["mean"] < 0 and eq:
            r["outcome"] = "B- shuffled lower, within +-0.02"
        elif sig and r["mean"] < 0:
            r["outcome"] = "E shuffled lower than block"
        elif eq:
            r["outcome"] = "D negligible (equivalent)"
        else:
            r["outcome"] = "F inconclusive"
    return res


def describe(reps, sessions=None):
    out = {}
    for p in PIPELINES:
        sv = [subj_values(r, p, sessions) for r in reps.values()]
        out[p] = {k: dict(mean=float(np.mean([v[k] for v in sv])), ci95_bca=bca([v[k] for v in sv]), n=len(sv),
                          n_positive=int(sum(v[k] > 0 for v in sv)) if k.startswith("d_") else None)
                  for k in sv[0]}
    return out


def flags(reps):
    """Engineering flags only (no scores), per pipeline x arm."""
    f = {}
    for rep in reps.values():
        for s in rep["sessions"]:
            for p in PIPELINES:
                r = s["pipelines"][p]
                arms = [("shuffled", a) for a in r["shuffled"]] + [("matched", a) for a in r["matched"]] + [("block", r["block"])]
                arms += [(f"{c}.{cv}", x[cv]) for c in ("nseg", "nperm") for x in r[c] for cv in ("shuffled", "block")]
                for name, a in arms:
                    g = f.setdefault(f"{p}/{name}", dict(cv_runs=0, folds=0, single_class_pred_folds=0,
                                                         undefined_folds=0, convergence_warnings=0, nonfinite=0))
                    g["cv_runs"] += 1; g["folds"] += a["n_folds"]
                    g["single_class_pred_folds"] += a["n_single_class_pred_folds"]
                    g["undefined_folds"] += a["n_undefined_folds"]; g["convergence_warnings"] += a["convergence_warnings"]
                    g["nonfinite"] += int(not finite(a["auc"]))
                    g["nonfinite"] += sum(int(not (finite(fr["auc"]) and finite(fr["ba"]))) for fr in a.get("folds", []))
    return f


def analyse(rdir, code_sha):
    inv = inventory()
    lee = load_all(rdir, "lee", CONF_SUBJECTS, code_sha, inv)                    # confirmatory: hard stop if incomplete
    vals = {p: [subj_values(lee[s], p)["d_auc"] for s in CONF_SUBJECTS] for p in PIPELINES}
    out = dict(confirmatory=dict(dataset="Lee2019_MI train phase", subjects=CONF_SUBJECTS, tests=confirm(vals)),
               lee_descriptive=describe(lee), lee_by_session={str(i + 1): describe(lee, {i}) for i in range(2)},
               lee_flags=flags(lee))
    out["lee_exploratory_spearman_subject_level_nseg_vs_d"] = {
        p: float(st.spearmanr([subj_values(lee[s], p)["nseg_shuf"] for s in CONF_SUBJECTS], vals[p]).statistic)
        for p in PIPELINES}
    for ds in ("bnci1", "bnci4"):
        try:
            reps = load_all(rdir, ds, BNCI_SUBJECTS, code_sha, inv)
            out[ds] = dict(status="complete", descriptive=describe(reps), flags=flags(reps))
            if ds == "bnci4":
                out[ds]["no_feedback_sessions_1_2"] = describe(reps, {0, 1})
                out[ds]["feedback_sessions_3_5"] = describe(reps, {2, 3, 4})
        except Incomplete as e:
            out[ds] = dict(status=f"incomplete, not summarised: {e}")
    return out


FROZEN_FILES = ("audit.py", "stats.py", "PREREGISTRATION.md", "tests_cv.py", "tests_stats.py", "loader_check.py", "env.sh")


def frozen_sha():
    fr = json.loads((HERE / "FROZEN.json").read_text())["sha256"]
    for name in FROZEN_FILES:
        if hashlib.sha256((HERE / name).read_bytes()).hexdigest() != fr[name]:
            sys.exit(f"STOP: {name} differs from FROZEN.json")
    if hashlib.sha256(INVENTORY.read_bytes()).hexdigest() != fr["a3_structure_out.txt"]:
        sys.exit("STOP: inventory differs from FROZEN.json")
    return fr["audit.py"]


def main(argv):
    if argv[:1] == ["--prerun"]:
        rdir = Path(argv[1]); inv = inventory()
        sha = hashlib.sha256((HERE / "audit.py").read_bytes()).hexdigest()
        reps = load_all(rdir, "lee", DEV_SUBJECTS, sha, inv)       # all four required, current code only
        out = dict(dev_subjects=sorted(reps), audit_sha256=sha, flags=flags(reps))
        txt = json.dumps(out, indent=1)
        (HERE / "logs" / "prerun_flags.json").write_text(txt)
        print(txt)
        return
    if argv[:1] == ["--unfrozen"]:
        out = analyse(Path(argv[1]), None); out["UNFROZEN_TEST_OUTPUT"] = True
        print(json.dumps(out, indent=1)); return
    code_sha = frozen_sha()
    out = analyse(HERE / "results", code_sha)
    out["frozen_audit_sha256"] = code_sha
    (HERE / "stats.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out["confirmatory"], indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
