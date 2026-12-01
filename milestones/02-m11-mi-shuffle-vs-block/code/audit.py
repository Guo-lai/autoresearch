"""M11 / A3 audit: within-session trial-shuffled k-fold vs contiguous-block (run-wise) CV, motor imagery L/R.

Usage:  python audit.py <lee|bnci1|bnci4> <subject> [--out DIR] [--workers N]
Writes <out>/<ds>_s<subject>.json.  Registration: PREREGISTRATION.md in this directory (authoritative).

Per session (unit of CV), for each pipeline:
  shuffled : StratifiedKFold(k, shuffle=True, random_state=SEED+r), r = 0..N_SHUF-1   (MOABB WithinSession practice)
  matched  : shuffled folds with the same per-fold class counts as the blocks (seeds SEED+3000+r, r = 0..N_SHUF-1)
  block    : k contiguous blocks in recording order (Lee: 5 x 20 trials; BNCI: one block per physical run)
  nseg     : diagnostic, true labels replaced by pseudo-labels constant on half-blocks (one half of every block is
             class 0, the other class 1); all 2^(k-1) orientations with block 0 fixed, or N_CTRL distinct ones if more;
             scored under shuffled (1 seed per configuration) and block CV
  nperm    : negative control, true labels permuted uniformly within session, scored under shuffled and block CV
Score per fold = ROC AUC of decision_function (primary) and balanced accuracy of predict; CV score = mean over folds
that contain both classes. Covariances (OAS, trial-local, label-free) are computed once per session.
"""
import os
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"
os.environ.setdefault("MOABB_DOWNLOAD_PROVIDER", "upstream")
import sys, json, hashlib, warnings, argparse, platform
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
CODE_SHA = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
SEED = 20261107
N_SHUF = 10
N_CTRL = 20
FMIN, FMAX = 8.0, 32.0
PIPELINES = ("CSP+LDA", "TS+LR")
DS_CODE = {"lee": 1, "bnci1": 2, "bnci4": 3}
GDF_DIR = Path("<DATA_DIR>/mne_data/BNCI2014_004_GDF")
LABEL_DIR = HERE.parent / "admission" / "m6" / "labels"
BNCI4_WIN = (0.0, 4.5)   # seconds after cue; MOABB BNCI2014_004 interval [3, 7.5] s after trial start, cue at 3 s


def no_network():
    def guard(ev, args):
        if ev in ("socket.connect", "socket.getaddrinfo"):
            raise RuntimeError("NETWORK_DISABLED")
    sys.addaudithook(guard)


# ---------------------------------------------------------------- data
def load_moabb(ds, subj):
    """Return list of sessions: dict(name, X (n,ch,t), y (n,) 0=left 1=right, block (n,) int, chron_ok)."""
    from moabb.paradigms import LeftRightImagery
    from moabb.datasets import Lee2019_MI, BNCI2014_001
    d = Lee2019_MI() if ds == "lee" else BNCI2014_001()
    ep, y, meta = LeftRightImagery(fmin=FMIN, fmax=FMAX).get_data(d, subjects=[subj], return_epochs=True)
    X = ep.get_data(copy=True).astype(np.float64)
    ev = ep.events[:, 0]
    yy = np.array([{"left_hand": 0, "right_hand": 1}[v] for v in y])
    out = []
    for sess in list(dict.fromkeys(meta["session"].tolist())):
        ix = np.flatnonzero(meta["session"].values == sess)
        if not np.all(np.diff(ix) == 1):
            raise ValueError(f"session {sess} rows not contiguous")
        runs = meta["run"].values[ix]
        run_order = list(dict.fromkeys(runs.tolist()))
        if ds == "lee":
            if run_order != ["1train"] or len(ix) != 100:
                raise ValueError(f"Lee session {sess}: runs {run_order}, n {len(ix)}")
            block = np.repeat(np.arange(5), 20)
        else:
            if run_order != [str(i) for i in range(6)] or len(ix) != 144:
                raise ValueError(f"BNCI001 session {sess}: runs {run_order}, n {len(ix)}")
            block = np.array([run_order.index(r) for r in runs])
        # chronological order inside every physical run
        for b in np.unique(block):
            jj = ix[block == b]
            if not np.all(np.diff(ev[jj]) > 0):
                raise ValueError(f"session {sess} block {b}: events not increasing")
        out.append(dict(name=str(sess), X=X[ix], y=yy[ix], block=block))
    return out, dict(sfreq=float(ep.info["sfreq"]), n_channels=len(ep.ch_names), n_times=X.shape[2])


def load_bnci4(subj):
    import mne
    import scipy.io as sio
    out = []
    info = None
    for k in range(1, 6):
        tag = "T" if k <= 3 else "E"
        f = GDF_DIR / f"B{subj:02d}{k:02d}{tag}.gdf"
        raw = mne.io.read_raw_gdf(f, preload=True, verbose="ERROR")
        eeg = [c for c in raw.ch_names if c.startswith("EEG:")]
        if eeg != ["EEG:C3", "EEG:Cz", "EEG:C4"] or raw.info["sfreq"] != 250.0:
            raise ValueError(f"{f.name}: channels {eeg} sfreq {raw.info['sfreq']}")
        raw.pick(eeg)
        raw.filter(FMIN, FMAX, method="iir", verbose="ERROR")
        fs = raw.info["sfreq"]
        a = raw.annotations
        smp = np.rint(a.onset * fs).astype(int)            # MNE: onset = (POS-1)/fs  -> sample = POS-1
        desc = np.array(a.description)
        order = np.argsort(smp, kind="stable")
        smp, desc = smp[order], desc[order]
        cues =[(s, d) for s, d in zip(smp, desc) if d in (("783",) if tag == "E" else ("769", "770"))]
        if tag == "E":
            lab = np.ravel(sio.loadmat(LABEL_DIR / f"B{subj:02d}{k:02d}E.mat")["classlabel"]).astype(int)
            if len(lab) != len(cues) or set(lab) - {1, 2}:
                raise ValueError(f"{f.name}: {len(lab)} labels vs {len(cues)} cues")
            y = lab - 1
        else:
            y = np.array([0 if d == "769" else 1 for _, d in cues])
        seg = smp[desc == "32766"]
        if len(seg) < 2 or seg[0] != 0:
            raise ValueError(f"{f.name}: 32766 markers {seg[:3]}")
        cs = np.array([s for s, _ in cues])
        # physical run = the 32766 segment containing the cue; segments without cues (e.g. EOG calibration) are
        # simply not runs. Not every file starts with an EOG segment (B0102T: first segment holds trials).
        run_raw = np.searchsorted(seg, cs, side="right") - 1
        uniq = list(dict.fromkeys(run_raw.tolist()))
        if uniq != sorted(uniq):
            raise ValueError(f"{f.name}: runs out of order")
        block = np.array([uniq.index(r) for r in run_raw])
        n0, n1 = int(round(BNCI4_WIN[0] * fs)), int(round(BNCI4_WIN[1] * fs))
        data = raw.get_data()
        if cs.max() + n1 + 1 > data.shape[1] or np.any(np.diff(cs) <= 0):
            raise ValueError(f"{f.name}: cue windows out of range or not increasing")
        X = np.stack([data[:, c + n0:c + n1 + 1] for c in cs])   # inclusive end, as MNE Epochs tmax
        out.append(dict(name=f"{k:02d}{tag}", X=X, y=y, block=block, cue_samples=cs.astype(int).tolist()))
        info = dict(sfreq=fs, n_channels=3, n_times=X.shape[2])
    return out, info


# ---------------------------------------------------------------- CV
def shuffled_folds(y, k, seed):
    from sklearn.model_selection import StratifiedKFold
    return [te for _, te in StratifiedKFold(k, shuffle=True, random_state=seed).split(np.zeros(len(y)), y)]


def block_folds(block):
    return [np.flatnonzero(block == b) for b in np.unique(block)]


def matched_folds(y, block, seed):
    """Shuffled folds whose per-fold class counts (and so sizes) equal those of the contiguous blocks, trials drawn
    at random from the whole session: isolates temporal separation from fold class composition / fold size."""
    rng = np.random.default_rng(seed)
    pools = {c: list(rng.permutation(np.flatnonzero(y == c))) for c in (0, 1)}
    folds = []
    for b in np.unique(block):
        f = []
        for c in (0, 1):
            m = int(((block == b) & (y == c)).sum())
            f += pools[c][:m]
            pools[c] = pools[c][m:]
        folds.append(np.sort(np.array(f, dtype=int)))
    return folds


def nseg_configs(k, rng, cap):
    """Distinct half-block orientations with block 0 fixed (a global label flip is equivalent): all 2^(k-1) if that
    is <= cap, else cap distinct ones drawn without replacement."""
    m = 2 ** (k - 1)
    codes = np.arange(m) if m <= cap else np.sort(rng.choice(m, size=cap, replace=False))
    return [[0] + [int(c >> i) & 1 for i in range(k - 1)] for c in codes]


def nseg_labels(block, config):
    """Pseudo-labels: in block j the first half (floor) gets class config[j], the rest 1-config[j]."""
    lab = np.empty(len(block), dtype=int)
    for j, b in enumerate(np.unique(block)):
        jj = np.flatnonzero(block == b)
        a = int(config[j])
        h = len(jj) // 2
        lab[jj[:h]] = a
        lab[jj[h:]] = 1 - a
    return lab


def make_pipeline_(name, n_channels):
    from sklearn.pipeline import make_pipeline
    if name == "CSP+LDA":
        from pyriemann.spatialfilters import CSP
        from sklearn.discriminant_analysis import LinearDiscriminantAnalysis
        return make_pipeline(CSP(nfilter=min(6, n_channels)), LinearDiscriminantAnalysis(solver="svd"))
    if name == "TS+LR":
        from pyriemann.tangentspace import TangentSpace
        from sklearn.linear_model import LogisticRegression
        return make_pipeline(TangentSpace(metric="riemann"), LogisticRegression(C=1.0, max_iter=1000))
    raise ValueError(name)


def run_cv(pipe, C, y, folds, keep_folds=False):
    from sklearn.metrics import roc_auc_score, balanced_accuracy_score
    n_ch = C.shape[1]
    aucs, bas, rec, conv, single_pred, undefined = [], [], [], 0, 0, 0
    allidx = np.arange(len(y))
    for te in folds:
        tr = np.setdiff1d(allidx, te)
        if len(np.unique(y[tr])) < 2:
            raise ValueError("training fold with one class")
        clf = make_pipeline_(pipe, n_ch)
        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            clf.fit(C[tr], y[tr])
            conv += sum("converge" in str(x.message).lower() for x in w)
        s = clf.decision_function(C[te])
        p = clf.predict(C[te])
        if len(np.unique(p)) < 2:
            single_pred += 1
        if len(np.unique(y[te])) < 2:
            undefined += 1
            a = b = float("nan")
        else:
            a, b = float(roc_auc_score(y[te], s)), float(balanced_accuracy_score(y[te], p))
            aucs.append(a); bas.append(b)
        if keep_folds:
            rec.append(dict(test_idx=np.asarray(te).astype(int).tolist(), n_test=int(len(te)),
                            n_test_pos=int(y[te].sum()), auc=a, ba=b,
                            n_pred_pos=int(p.sum()), finite_scores=bool(np.all(np.isfinite(s)))))
    r = dict(auc=float(np.mean(aucs)) if aucs else float("nan"), ba=float(np.mean(bas)) if bas else float("nan"),
             n_folds=len(folds), n_undefined_folds=undefined, n_single_class_pred_folds=single_pred,
             convergence_warnings=conv)
    if keep_folds:
        r["folds"] = rec
    return r


def session_task(args):
    """One (session, pipeline) unit; deterministic given its arguments."""
    ds, subj, si, sname, pipe, C, y, block = args
    k = len(np.unique(block))
    res = dict(shuffled=[], matched=[], block=None, nseg=[], nperm=[])
    # R: per seed, CV score = mean over folds; R = mean of the N_SHUF per-seed scalars (no averaging of predictions)
    for r in range(N_SHUF):
        res["shuffled"].append(dict(seed=SEED + r, **run_cv(pipe, C, y, shuffled_folds(y, k, SEED + r), keep_folds=True)))
    for r in range(N_SHUF):
        res["matched"].append(dict(seed=SEED + 3000 + r,
                                   **run_cv(pipe, C, y, matched_folds(y, block, SEED + 3000 + r), keep_folds=True)))
    res["block"] = run_cv(pipe, C, y, block_folds(block), keep_folds=True)
    configs = nseg_configs(k, np.random.default_rng([SEED, DS_CODE[ds], subj, si, 1]), N_CTRL)
    for j, cfg in enumerate(configs):
        ys = nseg_labels(block, cfg)
        res["nseg"].append(dict(rep=j, config=cfg, n_pos=int(ys.sum()),
                                shuffled=run_cv(pipe, C, ys, shuffled_folds(ys, k, SEED + 1000 + j)),
                                block=run_cv(pipe, C, ys, block_folds(block))))
    for j in range(N_CTRL):
        rng = np.random.default_rng([SEED, DS_CODE[ds], subj, si, j, 2])
        yp = rng.permutation(y)
        res["nperm"].append(dict(rep=j, shuffled=run_cv(pipe, C, yp, shuffled_folds(yp, k, SEED + 2000 + j)),
                                 block=run_cv(pipe, C, yp, block_folds(block))))
    return si, pipe, res


def versions():
    import sklearn, scipy, mne, pyriemann
    v = dict(python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__,
             sklearn=sklearn.__version__, mne=mne.__version__, pyriemann=pyriemann.__version__)
    try:
        import moabb
        v["moabb"] = moabb.__version__
    except Exception:
        pass
    return v


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("ds", choices=sorted(DS_CODE))
    ap.add_argument("subject", type=int)
    ap.add_argument("--out", default=str(HERE / "results"))
    ap.add_argument("--workers", type=int, default=1)
    a = ap.parse_args(argv)
    no_network()
    from pyriemann.estimation import Covariances
    sessions, info = (load_bnci4(a.subject) if a.ds == "bnci4" else load_moabb(a.ds, a.subject))
    tasks, meta = [], []
    for si, s in enumerate(sessions):
        C = Covariances("oas").fit_transform(s["X"])
        if not np.all(np.isfinite(C)):
            raise ValueError(f"non-finite covariance in session {s['name']}")
        bc = [[int((s["y"][s["block"] == b] == c).sum()) for c in (0, 1)] for b in np.unique(s["block"])]
        meta.append(dict(name=s["name"], n=int(len(s["y"])), k=int(len(bc)), block_class_counts=bc,
                         labels=s["y"].astype(int).tolist(), block=s["block"].astype(int).tolist(),
                         cue_samples=s.get("cue_samples"), n_channels=int(s["X"].shape[1]), n_times=int(s["X"].shape[2])))
        for p in PIPELINES:
            tasks.append((a.ds, a.subject, si, s["name"], p, C, s["y"], s["block"]))
        s["X"] = None
    del sessions
    if a.workers > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(a.workers) as pool:
            done = pool.map(session_task, tasks, chunksize=1)
    else:
        done = [session_task(t) for t in tasks]
    for si, p, res in done:
        meta[si].setdefault("pipelines", {})[p] = res
    rep = dict(dataset=a.ds, subject=a.subject, code_sha256=CODE_SHA,
               params=dict(SEED=SEED, N_SHUF=N_SHUF, N_CTRL=N_CTRL, FMIN=FMIN, FMAX=FMAX, PIPELINES=list(PIPELINES),
                           BNCI4_WIN=list(BNCI4_WIN)),
               data_info=info, versions=versions(), sessions=meta)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    tmp = out / f".{a.ds}_s{a.subject}.json.tmp"
    tmp.write_text(json.dumps(rep))
    tmp.replace(out / f"{a.ds}_s{a.subject}.json")
    print(f"done {a.ds} s{a.subject}: {len(meta)} sessions")


if __name__ == "__main__":
    main()
