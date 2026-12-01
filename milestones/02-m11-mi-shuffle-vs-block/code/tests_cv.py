"""Synthetic tests for audit.py CV machinery and the two negative controls (no real data).

python3 tests_cv.py            -> runs all checks, prints PASS/FAIL per check, exit 1 on any failure
python3 tests_cv.py --mutations -> additionally breaks each function on purpose and confirms some check fails
"""
import sys, types
import numpy as np
import audit as A

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def spd_drift(n, ch, drift, sep, rng, block=None):
    """Covariances whose per-channel log-variance follows a random walk over trials (step sd = drift; this is the
    kind of slow multidimensional drift a linear decoder can exploit when neighbouring trials share a label) and
    whose channel 1 variance depends on class (sep)."""
    y = rng.permutation(np.repeat([0, 1], n // 2))
    walk = np.cumsum(rng.standard_normal((n, ch)) * drift, axis=0)
    C = []
    for i in range(n):
        d = np.exp(walk[i])
        d[1] *= np.exp(sep * (y[i] - 0.5))
        A_ = rng.standard_normal((ch, 4 * ch))
        S = (A_ * d[:, None] ** 0.5) @ (A_ * d[:, None] ** 0.5).T / (4 * ch)
        C.append(S)
    return np.array(C), y


def run_checks():
    rng = np.random.default_rng(1)
    # --- fold structure
    block = np.repeat(np.arange(5), 20)
    bf = A.block_folds(block)
    check("block folds partition all trials", sorted(np.concatenate(bf).tolist()) == list(range(100)))
    check("block folds are contiguous runs of 20", all(np.array_equal(f, np.arange(i * 20, i * 20 + 20)) for i, f in enumerate(bf)))
    y = rng.permutation(np.repeat([0, 1], 50))
    sf = A.shuffled_folds(y, 5, 3)
    check("shuffled folds partition all trials", sorted(np.concatenate(sf).tolist()) == list(range(100)))
    check("shuffled folds stratified (10/10)", all(y[f].sum() == 10 and len(f) == 20 for f in sf))
    check("shuffled folds not contiguous", not all(np.all(np.diff(np.sort(f)) == 1) for f in sf))
    check("shuffled folds reproducible", all(np.array_equal(a, b) for a, b in zip(sf, A.shuffled_folds(y, 5, 3))))
    # --- nseg pseudo-labels
    blk = np.repeat(np.arange(6), 24)
    cfgs6 = A.nseg_configs(6, np.random.default_rng(0), 20)
    check("nseg configs: k=6 -> 20 distinct, block 0 fixed", len(cfgs6) == 20 and len({tuple(c) for c in cfgs6}) == 20 and all(c[0] == 0 for c in cfgs6))
    cfgs5 = A.nseg_configs(5, np.random.default_rng(0), 20)
    check("nseg configs: k=5 -> all 16 enumerated", sorted(map(tuple, cfgs5)) == sorted({(0,) + tuple((c >> i) & 1 for i in range(4)) for c in range(16)}))
    check("nseg configs: k=3 -> 4", len(A.nseg_configs(3, np.random.default_rng(0), 20)) == 4)
    for rep in range(5):
        ys = A.nseg_labels(blk, cfgs6[rep])
        ok = True
        for b in range(6):
            seg = ys[blk == b]
            ok &= bool(len(set(seg[:12])) == 1 and len(set(seg[12:])) == 1 and seg[0] != seg[12])
        ok &= all(ys[blk == b][0] == cfgs6[rep][b] for b in range(6))
        check(f"nseg rep {rep}: each block = two constant halves of opposite class, oriented by config", ok)
    uneven = np.concatenate([np.zeros(20, int), np.ones(40, int), np.full(20, 2)])
    ys = A.nseg_labels(uneven, [0, 1, 0])
    check("nseg on unequal blocks keeps per-block balance", all(ys[uneven == b].sum() * 2 == (uneven == b).sum() for b in range(3)))
    # --- matched folds
    yb5 = np.random.default_rng(7).permutation(np.repeat([0, 1], 50))
    ublk = np.repeat(np.arange(4), [20, 40, 20, 20])
    for blk_, yy in ((block, yb5), (ublk, yb5)):
        mf = A.matched_folds(yy, blk_, 11)
        want = sorted(((blk_ == b).sum(), int(yy[blk_ == b].sum())) for b in np.unique(blk_))
        check("matched folds: partition", sorted(np.concatenate(mf).tolist()) == list(range(len(yy))))
        check("matched folds: per-fold size and class counts equal blocks", sorted((len(f), int(yy[f].sum())) for f in mf) == want)
        check("matched folds: not the blocks themselves", not all(np.array_equal(f, np.flatnonzero(blk_ == b)) for f, b in zip(mf, np.unique(blk_))))
    # --- behaviour on synthetic data (instrument validity)
    C, y = spd_drift(100, 6, drift=0.0, sep=0.0, rng=np.random.default_rng(2))
    for p in A.PIPELINES:
        r = A.run_cv(p, C, y, A.shuffled_folds(y, 5, 0))
        check(f"{p}: pure noise, shuffled AUC near chance ({r['auc']:.2f})", abs(r["auc"] - 0.5) < 0.15)
    C, y = spd_drift(100, 6, drift=0.0, sep=1.5, rng=np.random.default_rng(3))
    for p in A.PIPELINES:
        r = A.run_cv(p, C, y, A.block_folds(block))
        check(f"{p}: real class effect, block AUC high ({r['auc']:.2f})", r["auc"] > 0.8)
    C, y = spd_drift(100, 8, drift=0.15, sep=0.0, rng=np.random.default_rng(4))
    for p in A.PIPELINES:
        aucs_s, aucs_b = [], []
        for j in range(5):
            ys = A.nseg_labels(block, cfgs5[3 + j])
            aucs_s.append(A.run_cv(p, C, ys, A.shuffled_folds(ys, 5, j))["auc"])
            aucs_b.append(A.run_cv(p, C, ys, A.block_folds(block))["auc"])
        check(f"{p}: drift only, nseg shuffled AUC above chance ({np.mean(aucs_s):.2f})", np.mean(aucs_s) > 0.60)
        check(f"{p}: drift only, nseg block AUC not above shuffled ({np.mean(aucs_b):.2f})", np.mean(aucs_b) < np.mean(aucs_s) - 0.1)
    # --- session_task output shape and determinism (small N to keep fast)
    A.N_SHUF, A.N_CTRL = 2, 2
    C, y = spd_drift(100, 4, drift=1.0, sep=1.0, rng=np.random.default_rng(5))
    t = ("lee", 9, 0, "1", "TS+LR", C, y, block)
    _, _, r1 = A.session_task(t)
    _, _, r2 = A.session_task(t)
    check("session_task deterministic", r1 == r2)
    check("session_task arms present", len(r1["matched"]) == 2 and len(r1["shuffled"]) == 2 and len(r1["nseg"]) == 2 and len(r1["nperm"]) == 2 and r1["block"]["n_folds"] == 5)
    check("shuffled seeds distinct", r1["shuffled"][0]["seed"] != r1["shuffled"][1]["seed"])
    check("block keeps fold records", len(r1["block"]["folds"]) == 5 and all(f["n_test"] == 20 for f in r1["block"]["folds"]))
    # undefined test fold is flagged, not silently scored
    yb = np.repeat([0, 1], 50)          # block 0..1 all class 0 -> test folds single-class
    r = A.run_cv("TS+LR", C, yb, A.block_folds(block))
    check("single-class test folds counted as undefined", r["n_undefined_folds"] >= 2)


MUTANTS = {
    "block_folds": lambda block: [np.flatnonzero(block >= 0)[i::5] for i in range(5)],
    "shuffled_folds": lambda y, k, seed: [np.arange(len(y))[i * (len(y) // k):(i + 1) * (len(y) // k)] for i in range(k)],
    "nseg_labels": lambda block, cfg: np.random.default_rng(0).permutation(np.arange(len(block)) % 2),
    "matched_folds": lambda y, block, seed: [np.flatnonzero(block == b) for b in np.unique(block)],
    "nseg_configs": lambda k, rng, cap: [[0] + [int(rng.integers(2)) for _ in range(k - 1)] for _ in range(min(cap, 2 ** (k - 1)))],
}

if __name__ == "__main__":
    run_checks()
    base = list(FAILS)
    if "--mutations" in sys.argv:
        for name, fn in MUTANTS.items():
            orig = getattr(A, name)
            setattr(A, name, fn)
            A.N_SHUF, A.N_CTRL = 10, 20
            FAILS.clear()
            try:
                run_checks()
            except Exception as e:
                FAILS.append(f"exception {e!r}")
            setattr(A, name, orig)
            print(f"MUTANT {name}: {'CAUGHT' if FAILS else 'NOT CAUGHT'} ({len(FAILS)} failing checks)")
            if not FAILS:
                base.append(f"mutant {name} not caught")
        FAILS[:] = base
    print("ALL PASS" if not base else f"FAILED: {base}")
    sys.exit(1 if base else 0)
