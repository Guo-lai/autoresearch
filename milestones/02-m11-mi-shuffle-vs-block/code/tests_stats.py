"""Counter-example tests for stats.py completeness checks and outcome classification (synthetic, no real data).

python3 tests_stats.py [--mutations]
"""
import sys, copy, math
import numpy as np
import stats as S

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def fold_recs(folds, y, auc, ba):
    return [dict(test_idx=list(map(int, f)), n_test=len(f), n_test_pos=int(sum(y[i] for i in f)), auc=auc, ba=ba,
                 n_pred_pos=1, finite_scores=True) for f in folds]


def arm(folds, y, auc=0.7, ba=0.65):
    return dict(auc=auc, ba=ba, n_folds=len(folds), n_undefined_folds=0, n_single_class_pred_folds=0,
                convergence_warnings=0, folds=fold_recs(folds, y, auc, ba))


def ctl(k):
    return dict(auc=0.5, ba=0.5, n_folds=k, n_undefined_folds=0, n_single_class_pred_folds=0, convergence_warnings=0)


def make_rep(ds, subj, blocks_per_session, sha="X"):
    import audit as A
    sessions = []
    for si, blocks in enumerate(blocks_per_session):
        k = len(blocks)
        y = np.array([v for b in blocks for v in b]); blk = np.array([i for i, b in enumerate(blocks) for _ in b])
        cfgs = A.nseg_configs(k, np.random.default_rng(0), S.PARAMS["N_CTRL"])
        pip = {p: dict(shuffled=[dict(seed=S.PARAMS["SEED"] + r, **arm(A.shuffled_folds(y, k, r), y, 0.75)) for r in range(S.PARAMS["N_SHUF"])],
                       matched=[dict(seed=S.PARAMS["SEED"] + 3000 + r, **arm(A.matched_folds(y, blk, r), y, 0.72)) for r in range(S.PARAMS["N_SHUF"])],
                       block=arm(A.block_folds(blk), y, 0.70),
                       nseg=[dict(rep=j, config=c, n_pos=50, shuffled=ctl(k), block=ctl(k)) for j, c in enumerate(cfgs)],
                       nperm=[dict(rep=j, shuffled=ctl(k), block=ctl(k)) for j in range(S.PARAMS["N_CTRL"])])
               for p in S.PIPELINES}
        sessions.append(dict(name=S.EXPECT[ds]["names"][si], n=len(y), k=k, block_class_counts=[],
                             labels=y.tolist(), block=blk.tolist(), pipelines=pip))
    return dict(dataset=ds, subject=subj, code_sha256=sha, params=copy.deepcopy(S.PARAMS), sessions=sessions)


def raises(rep, ds, subj, inv, sha="X"):
    try:
        S.check_result(rep, ds, subj, sha, inv)
        return False
    except S.Incomplete:
        return True


def run_checks():
    rng = np.random.default_rng(0)
    lee_blocks = [[rng.permutation([0] * (20 - c) + [1] * c).tolist() for c in (8, 12, 10, 11, 9)] for _ in range(2)]   # unequal per-block class counts, 50/50 overall
    inv = {("lee", 7): lee_blocks}
    good = make_rep("lee", 7, lee_blocks)
    check("complete result accepted", not raises(good, "lee", 7, inv))
    muts = {
        "wrong subject": lambda r: r.update(subject=8),
        "wrong code sha": lambda r: r.update(code_sha256="Y"),
        "param changed": lambda r: r["params"].update(N_SHUF=9),
        "one session missing": lambda r: r["sessions"].pop(),
        "label sequence changed": lambda r: r["sessions"][0]["labels"].__setitem__(0, 1 - r["sessions"][0]["labels"][0]),
        "block structure changed": lambda r: r["sessions"][1]["block"].__setitem__(19, 1),
        "n wrong": lambda r: r["sessions"][0].update(n=99),
        "pipeline missing": lambda r: r["sessions"][0]["pipelines"].pop("TS+LR"),
        "shuffled repeat missing": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["shuffled"].pop(),
        "shuffled seed wrong": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["shuffled"][3].update(seed=1),
        "block auc nan": lambda r: r["sessions"][1]["pipelines"]["TS+LR"]["block"].update(auc=float("nan")),
        "shuffled ba inf": lambda r: r["sessions"][1]["pipelines"]["TS+LR"]["shuffled"][0].update(ba=float("inf")),
        "undefined main fold": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["block"].update(n_undefined_folds=1),
        "nonfinite final fold": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["block"]["folds"][-1].update(auc=float("nan")),
        "fold auc above 1": lambda r: r["sessions"][0]["pipelines"]["TS+LR"]["shuffled"][2]["folds"][0].update(auc=1.3),
        "aggregate inconsistent": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["shuffled"][0].update(auc=0.9),
        "wrong test fold size": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["block"]["folds"][0].update(n_test=19),
        "test idx overlap": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["shuffled"][1]["folds"][0]["test_idx"].__setitem__(0, r["sessions"][0]["pipelines"]["CSP+LDA"]["shuffled"][1]["folds"][1]["test_idx"][0]),
        "block folds swapped": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["block"]["folds"].reverse(),
        "matched fold counts wrong": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["matched"].__setitem__(0, dict(seed=S.PARAMS["SEED"] + 3000, **arm(__import__("audit").shuffled_folds(np.array(r["sessions"][0]["labels"]), 5, 0), r["sessions"][0]["labels"], 0.72))),
        "shuffled folds unstratified": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["shuffled"].__setitem__(0, dict(seed=S.PARAMS["SEED"], **arm([list(range(i * 20, i * 20 + 20)) for i in range(5)], r["sessions"][0]["labels"], 0.75))),
        "wrong session name": lambda r: r["sessions"][0].update(name="0"),
        "nseg duplicate config": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["nseg"][1].update(config=r["sessions"][0]["pipelines"]["CSP+LDA"]["nseg"][0]["config"]),
        "matched missing": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"].pop("matched"),
        "nseg nonbinary config": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["nseg"][3]["config"].__setitem__(2, 2),
        "nseg config replaced (not full enumeration)": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["nseg"][3].update(config=[0, 1, 1, 1, 1, 1][:5] if r["sessions"][0]["pipelines"]["CSP+LDA"]["nseg"][3]["config"] != [0, 1, 1, 1, 1] else [0, 0, 0, 0, 0]),
        "control wrong fold count": lambda r: r["sessions"][1]["pipelines"]["TS+LR"]["nperm"][4]["block"].update(n_folds=4),
        "fold record missing": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["block"]["folds"].pop(),
        "nonfinite decision scores": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["block"]["folds"][0].update(finite_scores=False),
        "nseg rep missing": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["nseg"].pop(),
        "nperm auc nan": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["nperm"][2]["block"].update(auc=float("nan")),
        "auc stored as string": lambda r: r["sessions"][0]["pipelines"]["CSP+LDA"]["block"].update(auc="0.7"),
    }
    for name, m in muts.items():
        r = copy.deepcopy(good); m(r)
        check(f"rejects: {name}", raises(r, "lee", 7, inv))
    check("rejects subject absent from inventory", raises(good, "lee", 7, {}))
    # load_all: missing file is an error, never an exclusion
    import tempfile, json, pathlib
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d)
        (p / "lee_s7.json").write_text(json.dumps(good))
        try:
            S.load_all(p, "lee", [7, 8], "X", {**inv, ("lee", 8): lee_blocks}); ok = False
        except S.Incomplete:
            ok = True
        check("missing result file stops analysis", ok)
    # decomposition identities hold on both metrics
    v = S.session_values(good["sessions"][0], "CSP+LDA")
    check("AUC decomposition: d_strat + d_time == d_auc", abs(v["d_strat"] + v["d_time"] - v["d_auc"]) < 1e-12)
    check("BA decomposition: d_strat_ba + d_time_ba == d_ba", abs(v["d_strat_ba"] + v["d_time_ba"] - v["d_ba"]) < 1e-12)
    # holm
    check("holm adjusts", np.allclose(S.holm([0.01, 0.04]), [0.02, 0.04]) and np.allclose(S.holm([0.04, 0.01]), [0.04, 0.02]))
    # outcome classes
    def cls(mean, sd=0.02, n=50, seed=1):
        x = np.random.default_rng(seed).standard_normal(n); x = (x - x.mean()) / x.std(ddof=1) * sd + mean
        return S.confirm({"CSP+LDA": x, "TS+LR": x})["CSP+LDA"]["outcome"][0]
    def cls2(mean, sd=0.02, n=50, seed=1):
        x = np.random.default_rng(seed).standard_normal(n); x = (x - x.mean()) / x.std(ddof=1) * sd + mean
        return S.confirm({"CSP+LDA": x, "TS+LR": x})["CSP+LDA"]["outcome"][:2]
    check("large positive -> A", cls(0.06) == "A")
    check("small positive, tight -> B+", cls2(0.008, sd=0.01) == "B+")
    check("small negative, tight -> B-", cls2(-0.008, sd=0.01) == "B-")
    check("moderate positive, wide -> C", cls(0.02, sd=0.04) == "C")
    check("zero, tight -> D", cls(0.0, sd=0.01) == "D")
    check("negative -> E", cls(-0.04) == "E")
    check("zero, wide -> F", cls(0.0, sd=0.15) == "F")
    r = S.confirm({"CSP+LDA": np.zeros(50), "TS+LR": np.ones(50)})
    check("zero variance -> invalid", r["CSP+LDA"]["outcome"] == "invalid" and r["TS+LR"]["outcome"] == "invalid")


MUTANTS = {
    "finite": lambda x: True,
    "holm": lambda ps: list(ps),
}

if __name__ == "__main__":
    run_checks()
    base = list(FAILS)
    if "--mutations" in sys.argv:
        for name, fn in MUTANTS.items():
            orig = getattr(S, name); setattr(S, name, fn); FAILS.clear()
            try:
                run_checks()
            except Exception as e:
                FAILS.append(repr(e))
            setattr(S, name, orig)
            print(f"MUTANT {name}: {'CAUGHT' if FAILS else 'NOT CAUGHT'}")
            if not FAILS:
                base.append(f"mutant {name} not caught")
        orig = S.check_result; S.check_result = lambda *a, **k: None; FAILS.clear(); run_checks(); S.check_result = orig
        print(f"MUTANT check_result(no-op): {'CAUGHT' if FAILS else 'NOT CAUGHT'}")
        if not FAILS:
            base.append("mutant check_result not caught")
    print("ALL PASS" if not base else f"FAILED: {base}")
    sys.exit(1 if base else 0)
