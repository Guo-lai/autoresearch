"""M15 反例测试（登记第 7 节、第 5 节边界）。用法：python tests_prerun.py [--mutate]
--mutate 把校验函数置空，确认测试会失败（变异检验）。"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import constructions as K  # noqa: E402
import judge as J  # noqa: E402
import synth as S  # noqa: E402
import splits as SP  # noqa: E402

import tempfile  # noqa: E402
from pathlib import Path  # noqa: E402
import features as F  # noqa: E402
import prerun as PR  # noqa: E402
import formal as FM  # noqa: E402
import compare_rounds as CR  # noqa: E402

if "--mutate" in sys.argv:
    PR.picks_003523 = lambda ch_tsv: []
    PR.eeg_picks = lambda ch_tsv: []
    F.session_features = lambda runs: ([], None)
    F.read_eeglab = lambda set_path: __import__("mne").io.read_raw_eeglab(set_path, preload=True, verbose="error")
    J.check_complete = lambda confirm, results, sessions_expected, dev: list(confirm)
    J.label = lambda lo, hi, d=J.DELTA: "方向不确定"
    S.check_pass = lambda res, only_drift=False: {"x": {"ok": True, "stable": True}}
    S.supp_run = lambda workers, run=None: {"verdict": "pass", "n_mc": S.SUPP_MC}
    S.final_verdict = lambda grid_out, supp_out: "pass"
    S.grid_with_escalation = lambda workers, run=None: {"verdict": "pass", "n_mc": S.N_MC}
    SP.check = lambda out: True
    _sr = FM.subject_row
    FM.subject_row = lambda sess: {**_sr(sess), "delta|shuffled": 0.0}  # 被试 Δ 不再是会话均值
    FM.readback = lambda ds, trials, runs, key3: []
    FM.sens_valid = lambda row: row["n_done"] > 0 and not row["any_excluded"]  # v1.6 的宽松口径
    _kb = K.balance
    K.balance = lambda trials, k, key3, reps=K.R_REPS: {c: [dict(e, rel_pos=0.5, prev_none=e["prev_none"] + 0.0,
                                                                 run_edge=0.0) for e in v]
                                                      for c, v in _kb(trials, k, key3, reps).items()}
    FM.balance_summary = lambda recs, ds, subjects: {c: {} for c in K.CONSTRUCTIONS}
    FM.per_session_delta = lambda recs, ds, subjects: {}
    FM.read_groups = lambda ds: {}
    for _c in ("check_values", "check_structure", "check_identity", "check_fingerprint", "check_directory",
               "check_present", "check_balance", "check_rounds"):
        setattr(FM, _c, lambda *a, **k: None)

FAIL = []


def expect(name, cond):
    if not cond:
        FAIL.append(name)


def raises(fn):
    try:
        fn()
    except (ValueError, K.IntegrityError):
        return True
    return False


# 判定边界（第 5 节）
cases = [((0.01, 0.02), "正向，但等效范围内"), ((-0.02, -0.01), "反向，但等效范围内"),
         ((-0.01, 0.02), "实用等效于 0"), ((0.031, 0.1), "正向，超过实质阈"),
         ((0.01, 0.12), "正向，是否达实质阈不确定"), ((0.0, 0.02), "实用等效于 0"),
         ((-0.1, -0.031), "反向，超过实质阈"), ((-0.12, -0.01), "反向，是否达实质阈不确定"),
         ((-0.05, 0.05), "方向不确定"), ((0.03, 0.05), "正向，是否达实质阈不确定"),
         ((-0.03, 0.01), "方向不确定")]
for (lo, hi), want in cases:
    expect(f"label{lo,hi}", J.label(lo, hi) == want)

# 完整性（第 7 节）
conf = [f"s{i}" for i in range(10)]
ses = {s: ["1", "2", "3"] for s in conf}
good = {s: {"valid": True, "sessions": {x: {} for x in "123"}} for s in conf}
expect("complete-ok", not raises(lambda: J.check_complete(conf, good, ses, ["d1"])))
bad = dict(good); bad["x99"] = good["s0"]
expect("outsider", raises(lambda: J.check_complete(conf, bad, ses, ["d1"])))
bad = dict(good); bad["d1"] = good["s0"]
expect("dev-leak", raises(lambda: J.check_complete(conf + ["d1"], bad, {**ses, "d1": ["1"]}, ["d1"])))
bad = {s: (good[s] if i < 7 else {"valid": False, "sessions": {}}) for i, s in enumerate(conf)}
expect("subjects<80%", raises(lambda: J.check_complete(conf, bad, ses, [])))
bad = {s: {"valid": True, "sessions": {"1": {}, "2": None, "3": None}} for s in conf}
expect("sessions<80%", raises(lambda: J.check_complete(conf, bad, ses, [])))

# 构造（第 3.2 节）：类数、段数、确定性、结构准入
rng = np.random.default_rng(0)
cond = rng.permutation(np.repeat(np.array(["L", "O", "H"]), 50))
trials = [{"cond": str(c), "usable": True} for c in cond]
k = K.common_k(trials)
for c in K.CONSTRUCTIONS:
    idx, y, seg = K.draw(trials, k, c, ("t", "s", "1", 0))
    expect(f"{c}-n", len(idx) == 4 * k and len(set(idx)) == 4 * k)
    expect(f"{c}-classes", np.bincount(y).tolist() == [2 * k, 2 * k])
    expect(f"{c}-perseg", all((seg == i).sum() == k for i in range(4)))
    idx2, _, _ = K.draw(trials, k, c, ("t", "s", "1", 0))
    expect(f"{c}-determ", np.array_equal(idx, idx2))
idxB, yB, segB = K.draw(trials, k, "B", ("t", "s", "1", 0))
expect("B-bound", all(yB[segB == i].tolist() == [int(K.seg_labels(0)[i] == "H")] * k for i in range(4)))
_, yB2, segB2 = K.draw(trials, k, "B", ("t", "s", "1", K.R_REPS // 2))
expect("B-reversed", all(yB2[segB2 == i].tolist() == [int(i % 2 == 0)] * k for i in range(4)))
# k=4 的会话（每段每类恰 5 个可用 → k=4）在两种 CV 下都要能跑完（v1.2 的训练每类≥6 会让留区组对全报错）
seg4 = []
for i in range(4):
    seg4 += list(rng.permutation(["L"] * 5 + ["H"] * 5 + ["O"] * 5))
t4 = [{"cond": str(c), "usable": True} for c in seg4]
expect("k4-structure", K.structure_ok(t4)[:1] == (True,) and K.common_k(t4) == 4)
X4 = rng.standard_normal((len(t4), 6))
try:
    r4 = K.session_aucs(t4, X4, ("t", "k4", "1"))
    expect("k4-runs", all(np.isfinite(v) for v in r4["auc"].values()))
except K.IntegrityError as e:
    expect(f"k4-runs ({e})", False)
# k=4 逐折类数（第 7 节按 CV 分写）
_, y4, s4 = K.draw(t4, 4, "B", ("t", "k4", "1", 0))
for cv in K.CVS:
    for tr, te in K.folds(cv, y4, s4, 0):
        mn_tr, mn_te = K.MIN_PER_CLASS[cv]
        expect(f"k4-fold-{cv}", np.bincount(y4[tr]).min() >= mn_tr and np.bincount(y4[te]).min() >= mn_te
               and np.bincount(y4[te]).min() == (2 if cv == "shuffled" else 4))
try:
    p4 = K.session_perm(t4, X4, ("t", "k4", "1"))
    expect("k4-perm", p4 is not None and len(p4) == 6 and all(np.isfinite(v) for v in p4.values()))
except K.IntegrityError as e:
    expect(f"k4-perm ({e})", False)

# B 在 BABA 下实际抽中的真标签 = 段标签（r=9 / r=10 边界）
for r in (K.R_REPS // 2 - 1, K.R_REPS // 2):
    iB, yB_, sB = K.draw(trials, k, "B", ("t", "s", "1", r))
    lab = K.seg_labels(r)
    expect(f"B-truth-r{r}", all(trials[j]["cond"] == lab[sg] for j, sg in zip(iB, sB))
           and all(y_ == int(lab[sg] == "H") for y_, sg in zip(yB_, sB)))

# 合成验收 check_pass（4.1）：一套全部合格的假格；每个反例只违反一条目标检查，其余检查必须仍通过
def fake_cells(mut=None, n_mc=5, noise=0.001):
    out = []
    for c in S.cells():
        name, a, b = c[0], c[2], c[3]
        base = 0.5 + 0.3 * a / 1.2
        m = {"B|shuffled": base + 0.2 * b / 1.2, "C|shuffled": base, "T|shuffled": 0.5 + 0.3 * b / 1.2}
        m.update({"B|blockpair": m["B|shuffled"], "C|blockpair": base, "T|blockpair": m["T|shuffled"]})
        if mut:
            mut(name, m)
        m["delta|shuffled"] = m["B|shuffled"] - m["C|shuffled"]
        m["delta|blockpair"] = m["B|blockpair"] - m["C|blockpair"]
        mc = [{kk: v + (noise if i % 2 else -noise) for kk, v in m.items()} for i in range(n_mc)]
        out.append({"cell": name, "n_mc": n_mc, "mc": mc,
                    "mean": {kk: float(np.mean([x[kk] for x in mc])) for kk in m},
                    "se": {kk: float(np.std([x[kk] for x in mc], ddof=1) / np.sqrt(n_mc)) for kk in m}})
    return out

def failing(res):
    return sorted(n for n, c in S.check_pass(res).items() if not c["ok"])

expect("synth-allgood", failing(fake_cells()) == [] and all(c["stable"] for c in S.check_pass(fake_cells()).values()))

def setv(cell, **kv):
    return lambda n, m: m.update({kk.replace("_", "|"): v for kk, v in kv.items()}) if n == cell else None

iso = {  # 反例 → 唯一应失败的检查
    "null-T|shuffled": setv("linear-0.0-0.0", T_shuffled=0.53),
    "null-delta|shuffled-covers0": setv("linear-0.0-0.0", B_shuffled=0.51, C_shuffled=0.495),
    "k4null-T|blockpair": setv("k4-linear-0.0-0.0", T_blockpair=0.45),
    "k4null-delta|blockpair-covers0": setv("k4-linear-0.0-0.0", B_blockpair=0.505, C_blockpair=0.495),
    "loadonly-a0.6-delta|shuffled": setv("linear-0.6-0.0", B_shuffled=0.65 + 0.03),
    "k4load-a0.6-delta|blockpair": setv("k4-linear-0.6-0.0", B_blockpair=0.65 + 0.03),
    "loadonly-C|blockpair-mono": setv("linear-1.2-0.0", C_blockpair=0.63, B_blockpair=0.63),
    "driftonly-walk-b0.6-C|blockpair": setv("walk-0.0-0.6", C_blockpair=0.53),
    "driftonly-piecewise-T|shuffled-mono": setv("piecewise-0.0-1.2", T_shuffled=0.6),
    "driftonly-linear-B|shuffled-mono": setv("linear-0.0-1.2", B_shuffled=0.55),
}
for want, f in iso.items():
    got = failing(fake_cells(f))
    expect(f"synth-iso-{want} got={got}", got == [want])
# 零格 B、C 水平：Δ 须保持≈0，只能同时偏 → 恰好这两条失败
got = failing(fake_cells(setv("linear-0.0-0.0", C_shuffled=0.53, B_shuffled=0.53)))
expect(f"synth-iso-null-BC got={got}", got == ["null-B|shuffled", "null-C|shuffled"])

res_noisy = fake_cells()
for r in res_noisy:
    if r["cell"] == "linear-0.0-0.0":
        r["se"] = {kk: 0.02 for kk in r["se"]}
expect("synth-unstable", not all(c["stable"] for c in S.check_pass(res_noisy).values()))

# v1.8 补充运行：只判「只有漂移」一节；零格/只有负荷的反例不进它，漂移反例照样被抓
_full = fake_cells()
_supp = [r for r in _full if r["cell"] in S.SUPP_CELLS]
_names = set(S.check_pass(_supp, only_drift=True))
expect("supp-only-drift-names", _names == {n for n in S.check_pass(_full) if n.startswith("driftonly-")}
       | {f"supp-null-{c}|{v}" for c in "BCT" for v in K.CVS} and len(_names) == 30)
got = sorted(n for n, c in S.check_pass([r for r in fake_cells(setv("linear-0.0-0.0", T_blockpair=0.53))
                                         if r["cell"] in S.SUPP_CELLS], only_drift=True).items() if not c["ok"])
expect(f"supp-iso-null-T got={got}", got == ["supp-null-T|blockpair"])
# 最终判定：20 次运行（非漂移部分）× 补充运行
def _gout(mut=None, noise=0.001):
    cl = fake_cells(mut, n_mc=S.N_MC_MAX, noise=noise)
    return {"cells": cl, "checks": S.check_pass(cl), "n_mc": S.N_MC_MAX}
def _sout(mut=None, noise=0.001):
    cl = [r for r in fake_cells(mut, n_mc=S.SUPP_MC, noise=noise) if r["cell"] in S.SUPP_CELLS]
    return {"cells": cl, "checks": S.check_pass(cl, only_drift=True), "n_mc": S.SUPP_MC, "tag": S.SUPP_TAG}
def _off(o, name, field):
    if name in o["checks"]:
        o["checks"][name][field] = False
expect("final-pass", S.final_verdict(_gout(), _sout()) == "pass")
_g = _gout(); _off(_g, "driftonly-walk-B|shuffled-mono", "stable")
expect("final-grid-drift-unstable-ignored", S.final_verdict(_g, _sout()) == "pass")
_g = _gout(); _off(_g, "k4null-T|blockpair", "stable")
expect("final-grid-other-unstable", S.final_verdict(_g, _sout()) == "undetermined")
_g = _gout(); _off(_g, "loadonly-a0.6-delta|shuffled", "ok")
expect("final-grid-other-fail", S.final_verdict(_g, _sout()) == "fail")
expect("final-supp-fail", S.final_verdict(_gout(), _sout(setv("walk-0.0-1.2", B_shuffled=0.5))) == "fail")
_s = _sout(); _off(_s, "supp-null-C|shuffled", "stable")
expect("final-supp-unstable", S.final_verdict(_gout(), _s) == "undetermined")
_s = _sout(); _s["checks"].pop("supp-null-C|shuffled", None)
try:
    S.final_verdict(_gout(), _s); expect("final-supp-missing-check", False)
except K.IntegrityError:
    expect("final-supp-missing-check", True)
_s = _sout(); _s["tag"] = "synth"
try:
    S.final_verdict(_gout(), _s); expect("final-supp-wrong-tag", False)
except K.IntegrityError:
    expect("final-supp-wrong-tag", True)
expect("supp-allgood", all(c["ok"] and c["stable"] for c in S.check_pass(_supp, only_drift=True).values()))
_bad = [r for r in fake_cells(setv("walk-0.0-1.2", B_shuffled=0.5)) if r["cell"] in S.SUPP_CELLS]
got = sorted(n for n, c in S.check_pass(_bad, only_drift=True).items() if not c["ok"])
expect(f"supp-iso-walk-B-mono got={got}", got == ["driftonly-walk-B|shuffled-mono"])
def _supp_fake(noise):
    def run(cl, n_sub, n_mc, reps, workers, tag="synth"):
        calls.append((n_mc, tag, tuple(c[0] for c in cl)))
        return [r for r in fake_cells(n_mc=n_mc, noise=noise) if r["cell"] in S.SUPP_CELLS]
    return run
calls = []
o = S.supp_run(1, run=_supp_fake(0.001))
expect(f"supp-pass calls={calls}", o["verdict"] == "pass" and calls == [(S.SUPP_MC, S.SUPP_TAG, tuple(c for c in S.SUPP_CELLS))])
o = S.supp_run(1, run=_supp_fake(0.2))
expect("supp-unstable-no-escalation", o["verdict"] == "undetermined" and len(calls) == 2)
# 默认种子命名空间与 v1.7 逐位相同（9 元组旧任务 == 显式 "synth"）
_j = ("linear-0.0-0.0", "linear", 0.0, 0.0, S.N_TRIALS, None, 0, 0, 2)
expect("supp-default-tag-identical", S._one_session(_j)[3] == S._one_session(_j + ("synth",))[3]
       and S._one_session(_j)[3] != S._one_session(_j + (S.SUPP_TAG,))[3])

# 5→20 加跑：假运行真的生成 M 个蒙特卡洛值；5 次噪声大、20 次噪声小
calls = []
def fake_run(stable_at):
    def run(cl, n_sub, n_mc, reps, workers):
        calls.append(n_mc)
        return fake_cells(n_mc=n_mc, noise=0.001 if n_mc in stable_at else 0.05)
    return run
out = S.grid_with_escalation(1, run=fake_run({S.N_MC_MAX}))
expect("escalate-pass", out["verdict"] == "pass" and out["n_mc"] == S.N_MC_MAX and len(out["cells"][0]["mc"]) == S.N_MC_MAX
       and calls == [S.N_MC, S.N_MC_MAX])
calls.clear()
out = S.grid_with_escalation(1, run=fake_run(set()))
expect("escalate-undetermined", out["verdict"] == "undetermined" and calls == [S.N_MC, S.N_MC_MAX])
calls.clear()
out = S.grid_with_escalation(1, run=fake_run({S.N_MC}))
expect("no-escalate", out["verdict"] == "pass" and calls == [S.N_MC])
calls.clear()
bad = lambda cl, n_sub, n_mc, reps, workers: (calls.append(n_mc), fake_cells(setv("walk-0.0-0.6", C_blockpair=0.53), n_mc=n_mc))[1]
out = S.grid_with_escalation(1, run=bad)
expect("stable-fail-no-escalate", out["verdict"] == "fail" and calls == [S.N_MC])

# 汇总层级（手算）：2 被试 × 3 次蒙特卡洛
cl = [("x", "linear", 0, 0, 150, None, True)]
rows = [("x", m, s, {"B|shuffled": v}, j) for (m, s, v, j) in
        [(0, 0, 0.4, 0), (0, 1, 0.6, 1), (1, 0, 0.7, 0), (1, 1, 0.7, 0), (2, 0, 0.5, 0), (2, 1, 0.3, 3)]]
ag = S.aggregate(cl, rows, n_sub=2, n_mc=3)[0]
q = np.array([0.5, 0.7, 0.4])
expect("agg-mean", abs(ag["mean"]["B|shuffled"] - q.mean()) < 1e-12)
expect("agg-se", abs(ag["se"]["B|shuffled"] - q.std(ddof=1) / np.sqrt(3)) < 1e-12)
expect("agg-reject", abs(ag["reject_rate"] - 4 / 10) < 1e-12)
expect("agg-missing", raises(lambda: S.aggregate(cl, rows[:-1], n_sub=2, n_mc=3)))

# 补抽：前两次结构不合格、第三次合格 → j=2；永远不合格 → 第 20 次后作业错误
orig = S.make_session
cnt = {"n": 0}
def flaky(a_, b_, drift, rng, n_trials=150, cos_uv=None, k4=False):
    cnt["n"] += 1
    t_, X_ = orig(a_, b_, drift, rng, n_trials, cos_uv, k4)
    if cnt["n"] <= 2:
        t_ = [{"cond": "L", "usable": True} for _ in t_]
    return t_, X_
S.make_session = flaky
expect("redraw-j", S._one_session(("x", "linear", 0.0, 0.0, 150, None, 0, 0, 2))[4] == 2)
S.make_session = lambda *a_, **kw: ([{"cond": "L", "usable": True}] * 60, np.zeros((60, 30)))
expect("redraw-cap", raises(lambda: S._one_session(("x", "linear", 0.0, 0.0, 150, None, 0, 0, 2))))
S.make_session = orig

# wcal：三会话须全部合格（整人排除）；方差传播手算
okt = t4
badt = [{"cond": "L", "usable": True}] * 60
jobs, exc = S.wcal_jobs({"ds003523": {"a": ({"ses-01": okt, "ses-02": okt, "ses-03": okt}, 6),
                                      "b": ({"ses-01": okt, "ses-02": badt, "ses-03": okt}, 6)},
                         "ds004117": {"c": ({"ses-01": okt}, 6), "d": ({"ses-01": badt}, 6)}})
expect("wcal-whole-subject", {(j[0], j[1]) for j in jobs} == {("ds003523", "a"), ("ds004117", "c")}
       and len(jobs) == 4 * S.N_WCAL and ["ds003523", "b", "not all 3 sessions structurally ok"] in exc)
vals = {("p", "1"): [0.4, 0.6], ("p", "2"): [0.5, 0.5], ("q", "1"): [0.3, 0.5]}
rows = [("ds", sb, se, m, {"B|shuffled": v}) for (sb, se), vv in vals.items() for m, v in enumerate(vv)]
wc = S.wcal_aggregate(rows, n_wcal=2)["ds"]["B|shuffled"]
var_p = (np.var([0.4, 0.6], ddof=1) + 0.0) / 4
var_q = np.var([0.3, 0.5], ddof=1)
s_ = np.sqrt(var_p + var_q) / 2
expect("wcal-s", abs(wc["s"] - s_) < 1e-12 and abs(wc["w"] - 2.576 * s_) < 1e-12)
expect("wcal-m0", abs(wc["m0"] - np.mean([0.5, 0.4])) < 1e-12 and wc["n_subjects"] == 2 and wc["n_sessions"] == 3)
expect("wcal-flag", wc["m0_flag"] == (abs(wc["m0"] - 0.5) > 3 * s_ / np.sqrt(2)))

# 名单断言（第 9 节第 2 条）：原名单通过；开发被试混入确认集、改预跑名单、混入同一 Original_ID → 断言失败
import copy  # noqa: E402
base = SP.lists()
expect("splits-ok", SP.check(base) is True)
def splits_fails(mod):
    o = copy.deepcopy(base); mod(o)
    try:
        SP.check(o)
    except AssertionError:
        return True
    return False
expect("splits-devleak", splits_fails(lambda o: (o["ds003523"]["confirm"].append(o["ds003523"]["dev"][0]),
                                                 o["ds003523"]["confirm"].pop(0))))
expect("splits-prerun", splits_fails(lambda o: o["ds003523"].__setitem__("dev_prerun", ["sub-018"])))
expect("splits-dupid", splits_fails(lambda o: (o["ds003523"]["confirm"].pop(0), o["ds003523"]["confirm"].append("sub-036"),
                                              o["ds003523"].__setitem__("excluded", []))))
expect("splits-4117", splits_fails(lambda o: o["ds004117"]["confirm"].append("sub-009")))

# 通道选择与 onset 顺序（登记第 2 节、3.1 第 1 条，v1.5）
_td = Path(tempfile.mkdtemp())
def _tsv(name, rows):
    p = _td / name
    p.write_text("name\ttype\tunits\n" + "".join(f"{n}\t{t}\tn/a\n" for n, t in rows))
    return p
_ch63 = [(f"E{i}", "n/a") for i in range(63)]
expect("picks3523-ok", PR.picks_003523(_tsv("a.tsv", _ch63 + [("VEOG", "n/a"), ("EKG", "n/a")])) == [f"E{i}" for i in range(63)])
expect("picks3523-62", raises(lambda: PR.picks_003523(_tsv("b.tsv", _ch63[:-1] + [("VEOG", "n/a"), ("EKG", "n/a")]))))
expect("picks3523-noEKG", raises(lambda: PR.picks_003523(_tsv("c.tsv", _ch63 + [("VEOG", "n/a"), ("X", "n/a")]))))
expect("picks3523-2VEOG", raises(lambda: PR.picks_003523(_tsv("f.tsv", _ch63 + [("VEOG", "n/a"), ("VEOG", "n/a")]))))
expect("picks3523-dupname", raises(lambda: PR.picks_003523(_tsv("g.tsv", _ch63[:-1] + [("E0", "n/a"), ("VEOG", "n/a"), ("EKG", "n/a")]))))
expect("picks4117-ok", PR.eeg_picks(_tsv("d.tsv", [("A", "EEG"), ("B", "EOG"), ("C", "eeg")])) == ["A", "C"])
expect("picks4117-empty", raises(lambda: PR.eeg_picks(_tsv("e.tsv", [("A", "n/a")]))))
expect("onset-decreasing", raises(lambda: F.session_features([("x.set", [{"onset": 2.0, "cond": "L", "bad": False},
                                                                         {"onset": 1.0, "cond": "H", "bad": False}], None)])))

# v1.6（容器 Codex v16b）：全会话窗口越界、无一可用试次时，不能在特征步抛异常，须走到结构准入判不合格
_pp = F.preprocess
F.preprocess = lambda set_path, eeg_picks=None: np.zeros((5, 100))
try:
    _tr, _X = F.session_features([("x.set", [{"onset": float(i), "cond": "LH"[i % 2], "bad": False, "src_id": i} for i in range(40)], None)])
    expect("no-usable-reaches-admission", _X is not None and _X.shape == (40, 15) and np.isnan(_X).all()
           and K.structure_ok(_tr)[0] is False)
except Exception:
    expect("no-usable-reaches-admission", False)
F.preprocess = _pp

# 正式驱动（v1.6，容器 Codex m15-formal-v1 后重写）：每个校验一个反例；正常时须以该校验的报错原因失败，
# 单独置空该校验后不再以该原因失败（逐项变异检验）。
import json as _json  # noqa: E402
import shutil as _sh  # noqa: E402
_L = _json.load(open(Path(FM.HERE) / "SUBJECT_LISTS.json"))
_FP = FM.fingerprint()
_keys = sorted(FM.AUC_KEYS)


def _rec(ds, sub, ses, status="done", d=0.02, drop_run=None):
    r = {"dataset": ds, "subject": sub, "session": ses, "drop_run": drop_run, "status": status,
         "fingerprint": _FP, "R_REPS": K.R_REPS, "N_PERM": K.N_PERM, "n_trials": 150}
    if status == "excluded":
        r.update(reason="usable L=4 H=4 < 20", k=None, n_usable={"L": 4, "H": 4}, per_segment_LH=[[1, 1]] * 4)
        return r
    r.update(k=12, n_usable={"L": 48, "H": 48}, per_segment_LH=[[12, 12]] * 4)
    if status == "done":
        auc = {k: 0.6 for k in _keys}
        for v in K.CVS:
            auc[f"B|{v}"] = 0.6 + d
            auc[f"delta|{v}"] = auc[f"B|{v}"] - auc[f"C|{v}"]
        bal = {f: 0.5 for f in FM.BALANCE_FIELDS}
        bal.update(prev_L=0.3, prev_H=0.3, prev_O=0.3, prev_none=0.1, run_edge=10.0, idx=70.0, runs={"1": 48})
        r.update(auc=auc, perm={k: 0.5 for k in _keys},
                 balance={c: [dict(bal) for _ in range(K.R_REPS)] for c in K.CONSTRUCTIONS})
    else:
        r["error"] = "not converged"
    return r


def _put(root, r):
    _json.dump(r, open(FM.session_file(root, r["dataset"], r["subject"], r["session"], r["drop_run"]), "w"))


def _world(edit=None):
    root = Path(tempfile.mkdtemp())
    for ds in FM.SESSIONS:
        (root / ds).mkdir()
        for i, sub in enumerate(_L[ds]["confirm"]):
            for j, ses in enumerate(FM.SESSIONS[ds]):
                _put(root, _rec(ds, sub, ses, d=0.01 * (i % 5) + 0.001 * j))
    for sub, run in FM.FLAGGED_RUNS["ds004117"]:
        _put(root, _rec("ds004117", sub, "ses-01", drop_run=run))
    _json.dump({"datasets": {ds: {k: {"w": 0.02, "m0_flag": False} for k in _keys} for ds in FM.SESSIONS}},
               open(root / "wcal.json", "w"))
    if edit:
        edit(root)
    return root


def _run(edit=None, post=None):
    """返回 (结果或 None, 报错原文或 None)。改坏之后写一致性凭据（DEVIATIONS 第 2 条），post 在凭据之后再动文件。"""
    root = _world(edit)
    (root / FM.ROUNDS_CERT).write_text(_json.dumps(CR.certificate(root)))
    if post:
        post(root)
    try:
        return FM.aggregate(root / "", root / "wcal.json", root / "out.json"), None
    except Exception as e:
        return None, f"{type(e).__name__}: {e}"
    finally:
        _sh.rmtree(root)


_res, _e = _run()
_x = [0.01 * (i % 5) + 0.001 for i in range(len(_L["ds003523"]["confirm"]))]
expect(f"formal-ok {_e}", _e is None and _res["ds003523"]["status"] == "complete"
       and _res["ds003523"]["main"]["n"] == 55 and abs(_res["ds003523"]["main"]["Q1"]["mean"] - float(np.mean(_x))) < 1e-9
       and _res["ds004117"]["main"]["n"] == 21 and _res["ds004117"]["gates"]["done_sessions"] == [21, 21])

_res, _e = _run(lambda root: _put(root, _rec("ds003523", "sub-013", "ses-03", "excluded")))
expect(f"formal-whole-subject-excluded {_e}", _e is None and "sub-013" not in _res["ds003523"]["main"]["subjects"]
       and _res["ds003523"]["main"]["n"] == 54 and _res["ds003523"]["gates"]["done_sessions"] == [164, 164]
       and "sub-013" in _res["ds003523"]["descriptive_remaining_sessions"]["subjects"])


def _fail_many(root):
    for sub in _L["ds004117"]["confirm"][:5]:
        _put(root, _rec("ds004117", sub, "ses-01", "failed"))


_res, _e = _run(_fail_many)
expect(f"formal-failed>20% {_e}", _e is None and _res["ds004117"]["status"] == "数据不全"
       and _res["ds004117"]["gates"]["done_sessions"] == [16, 21])

_s0, _s1 = _L["ds004117"]["confirm"][:2]
_dev = _L["ds004117"]["dev_prerun"][0]


def _bad(field, val, sub=_s0, ds="ds004117", ses="ses-01", drop_run=None):
    def edit(root):
        r = _rec(ds, sub, ses, drop_run=drop_run)
        r[field] = val
        _put(root, r) if field not in ("subject", "drop_run") else _json.dump(
            r, open(FM.session_file(root, ds, sub, ses, drop_run), "w"))
    return edit


def _bad_delta(root):
    r = _rec("ds004117", _s0, "ses-01")
    r["auc"]["delta|shuffled"] += 0.1
    _put(root, r)


def _rename(root):
    p = FM.session_file(root, "ds004117", _s0, "ses-01")
    p.rename(p.with_name("copy.json"))


# 敏感性（剔除标记会话）：剩余会话中有 failed 的被试不得纳入（agy 159 第 2 条）；未被剔除的被试按主分析标准
def _flag_fail(root):
    _put(root, _rec("ds003523", "sub-075", "ses-02", "failed"))
    _put(root, _rec("ds003523", "sub-079", "ses-02", "excluded"))


_res, _e = _run(_flag_fail)
_sd = _res and _res["ds003523"]["sensitivity_drop_flagged_sessions"]["subjects"]
expect(f"formal-sensitivity-strict {_e}", _e is None and "sub-075" not in _sd and "sub-079" not in _sd
       and "sub-086" in _sd and len(_sd) == 53)
_res, _e = _run()
_d = _res and _res["ds003523"]
_grp = _d and _d["by_group"]
expect(f"formal-descriptive-extras {_e}", _e is None and _grp["mTBI"]["n"] + _grp["Control"]["n"] == 55
       and _grp["unknown"] == [] and set(_d["per_session_delta"]) == {"ses-01", "ses-02", "ses-03"}
       and abs(_d["per_session_delta"]["ses-02"]["Q1"]["mean"]
               - float(np.mean([0.01 * (i % 5) + 0.001 for i in range(55)]))) < 1e-9
       and abs(_d["balance_diagnostics"]["B"]["prev_none"] - 0.1) < 1e-12
       and "by_group" not in _res["ds004117"] and set(_res["ds004117"]["balance_diagnostics"]) == set(K.CONSTRUCTIONS))

# 平衡诊断函数直接测试：合成会话（4 个 run，原始 run 号 2/3/5/6），与逐项手算对照
_tr = []
for _ri, (_lab, _n) in enumerate(((2, 40), (3, 40), (5, 40), (6, 40))):
    for _j in range(_n):
        _c = "LHO"[(_j * 7 + _ri) % 3]
        _tr.append({"cond": _c, "usable": _c != "O", "bad": False, "run": _ri, "run_label": _lab,
                    "pos_in_run": _j, "n_in_run": _n, "onset": float(_j), "src_id": _j})
_kk = K.common_k(_tr)
_bal = K.balance(_tr, _kk, ("dsX", "s", "ses-01"), reps=2)
_segpos = {}
for _seg in K.segments(len(_tr)):
    for _p, _j in enumerate(_seg):
        _segpos[int(_j)] = _p / (len(_seg) - 1)
_hand_ok = set(_bal) == set(K.CONSTRUCTIONS) and all(len(_bal[c]) == 2 for c in _bal)
for _c in K.CONSTRUCTIONS:
    for _r in range(2):
        _idx = K.draw(_tr, _kk, _c, ("dsX", "s", "ses-01", _r))[0]
        _prev = ["none" if _tr[j]["pos_in_run"] == 0 else _tr[j - 1]["cond"] for j in _idx]
        _want = {"rel_pos": np.mean([_segpos[int(j)] for j in _idx]),
                 **{f"prev_{x}": _prev.count(x) / len(_idx) for x in ("L", "H", "O", "none")},
                 "run_edge": np.mean([min(_tr[j]["pos_in_run"], 39 - _tr[j]["pos_in_run"]) for j in _idx]),
                 "idx": np.mean(_idx)}
        _got = _bal[_c][_r]
        _hand_ok &= all(abs(_got[f] - _want[f]) < 1e-12 for f in _want)
        _hand_ok &= _got["runs"] == {str(x): sum(1 for j in _idx if _tr[j]["run_label"] == x)
                                     for x in (2, 3, 5, 6) if any(_tr[j]["run_label"] == x for j in _idx)}
        _hand_ok &= sum(_got["runs"].values()) == 4 * _kk
expect("balance-direct-hand", _hand_ok)
# run 首试次可用且必被抽到的会话：每 run 首试次为 L 且该段 L 恰好 k/2 个 → prev_none > 0
_tr2 = [dict(t) for t in _tr]
for t in _tr2:
    if t["pos_in_run"] == 0:
        t["cond"], t["usable"] = "L", True
_b2 = K.balance(_tr2, K.common_k(_tr2), ("dsX", "s", "ses-01"), reps=1)
_idx2 = K.draw(_tr2, K.common_k(_tr2), "C", ("dsX", "s", "ses-01", 0))[0]
_none = sum(1 for j in _idx2 if _tr2[j]["pos_in_run"] == 0) / len(_idx2)
expect("balance-prev-none", abs(_b2["C"][0]["prev_none"] - _none) < 1e-12)

# balance_summary 的 run 汇总：会话 a 有 run 1、5（run 5 从未入选，按 0 计入），会话 b 只有 run 1
def _bs_rec(runs_list):
    return {"balance": {c: [{**{f: 0.5 for f in FM.BALANCE_FIELDS}, "runs": dict(x)} for x in runs_list]
                        for c in K.CONSTRUCTIONS}}


_bs = FM.balance_summary({("a", "ses-01"): _bs_rec([{"1": 16, "5": 0}, {"1": 16, "5": 0}]),
                          ("b", "ses-01"): _bs_rec([{"1": 16}, {"1": 16}]),
                          ("c", "ses-01"): _bs_rec([{"1": 12, "5": 4}, {"1": 8, "5": 8}])},
                         "ds004117", ["a", "b", "c"])
_rf = _bs["B"].get("run_frac", {})
expect("balance-summary-run-frac", set(_rf) == {"1", "5"} and _rf["5"]["n_sessions"] == 2
       and abs(_rf["5"]["mean"] - (0 + 0.375) / 2) < 1e-12 and _rf["1"]["n_sessions"] == 3
       and abs(_rf["1"]["mean"] - (1 + 1 + 0.625) / 3) < 1e-12 and _bs["C"].get("run_frac") == _rf)
# balance 输出每次重复都含会话的全部 run 号（未入选记 0）
_tr3 = [dict(t) for t in _tr] + [{"cond": "O", "usable": False, "bad": False, "run": 4, "run_label": 9,
                                   "pos_in_run": 0, "n_in_run": 1, "onset": 0.0, "src_id": 1}]
expect("balance-runs-all-keys", all(set(e["runs"]) == {"2", "3", "5", "6", "9"} and e["runs"]["9"] == 0
                                    for e in K.balance(_tr3, K.common_k(_tr3), ("dsX", "s", "ses-01"), reps=1)["B"]))

# 回读断言（第 7 节）：合成事件表 + 合成试次表；只坏一个被抽中的试次也要被拒
_rbdir = Path(tempfile.mkdtemp())


def _rb_world(ds, mutate=None):
    if ds == "ds003523":
        rows = [["onset", "duration", "trial_type", "value"]]
        trials = []
        for i in range(30):
            v = ("S  1", "S  3", "S  2")[i % 3]
            rows.append([f"{2.5 * i + 1:.3f}", "0", "Stim Onset", v])
            rows.append([f"{2.5 * i + 2.3:.3f}", "0", "Response: Correct", "S201"])
            trials.append({"cond": {"S  1": "L", "S  3": "H", "S  2": "O"}[v], "usable": v != "S  2", "bad": False,
                           "run": 0, "run_label": 1, "pos_in_run": i, "n_in_run": 30,
                           "onset": float(f"{2.5 * i + 1:.3f}"), "src_id": i})
    else:
        rows = [["onset", "duration", "trial", "event_type", "memory_cond", "task_role"]]
        trials = []
        for i in range(1, 31):
            mc = ("3", "7", "5")[i % 3]
            rows.append([f"{6.0 * i:.3f}", "0", str(i), "show_letter", mc, "memorize"])
            rows.append([f"{6.0 * i + 1:.3f}", "0", str(i), "show_dash", mc, "n/a"])
            trials.append({"cond": {"3": "L", "7": "H", "5": "O"}[mc], "usable": mc != "5", "bad": False,
                           "run": 0, "run_label": 1, "pos_in_run": i - 1, "n_in_run": 30,
                           "onset": float(f"{6.0 * i + 1:.3f}"), "src_id": i})
    if mutate:
        mutate(rows, trials, _rb_pick(ds, trials))
    ev = _rbdir / f"{ds}_x_events.tsv"
    ev.write_text("".join("\t".join(r) + "\n" for r in rows))
    return trials, [(str(_rbdir / f"{ds}_x_eeg.set"), None, [])]


def _rb_pick(ds, trials):  # 与 FM.readback 同一抽法（种子、可用集）
    usable = [i for i, t in enumerate(trials) if t["usable"]]
    rng = np.random.default_rng(K.seed(ds, "s", "ses-01", "readback"))
    return sorted(int(i) for i in rng.choice(np.array(usable), size=3, replace=False))


def _rb_raises(ds, mutate=None):
    tr, runs = _rb_world(ds, mutate)
    try:
        FM.readback(ds, tr, runs, (ds, "s", "ses-01"))
    except ValueError:
        return True
    return False


def _same_cond_other(trials, i):
    return next(j for j in range(len(trials)) if j != i and trials[j]["cond"] == trials[i]["cond"])


def _swap_onset_same_cond(rows, trials, pick):  # 只改一个被抽中试次：onset 取另一个同条件试次的值（另一试次不动）
    i = pick[0]
    trials[i]["onset"] = trials[_same_cond_other(trials, i)]["onset"]


def _shift_id_same_cond(rows, trials, pick):  # 只把一个被抽中试次的事件表身份指到另一个同条件试次
    i = pick[1]
    trials[i]["src_id"] = trials[_same_cond_other(trials, i)]["src_id"]


def _flip_one(rows, trials, pick):
    t = trials[pick[2]]
    t["cond"] = {"L": "H", "H": "L"}[t["cond"]]


def _dup_stim_row(rows, trials, pick):  # ds003523 事件表在被抽中试次之前多出一条 Stim Onset 行
    k = 1 + 2 * pick[0]
    rows.insert(k, list(rows[k]))


def _bad_one(rows, trials, pick):  # ds004117 只把一个被抽中试次标成 bad_trial
    sid = str(trials[pick[0]]["src_id"])
    for r in rows[1:]:
        if r[2] == sid and r[3] == "show_letter":
            r[5] = "bad_trial"


def _bad_field_one(rows, trials, pick):  # 只改试次表一个被抽中试次的 bad 字段（usable 不变）
    trials[pick[0]]["bad"] = True


def _drop_id(rows, trials, pick):  # ds004117 事件表里没有该试次身份
    sid = str(trials[pick[1]]["src_id"])
    rows[:] = [r for r in rows if r[2] != sid]


for _ds in ("ds003523", "ds004117"):
    _trs, _rns = _rb_world(_ds)
    expect(f"readback-ok-{_ds}", not _rb_raises(_ds)
           and FM.readback(_ds, _trs, _rns, (_ds, "s", "ses-01")) == _rb_pick(_ds, _trs))
    for _m in (_swap_onset_same_cond, _shift_id_same_cond, _flip_one, _bad_field_one):
        expect(f"readback-{_m.__name__}-{_ds}", _rb_raises(_ds, _m))
expect("readback-dup-stim-row", _rb_raises("ds003523", _dup_stim_row))
expect("readback-bad-one", _rb_raises("ds004117", _bad_one))
expect("readback-missing-id", _rb_raises("ds004117", _drop_id))

# run_session 集成：已有旧结果、回读失败 → 抛出，旧文件已删，不写 failed 或任何结果文件
_out = Path(tempfile.mkdtemp())
_trs, _rns = _rb_world("ds003523", _flip_one)
_old = FM.session_file(_out, "ds003523", "s", "ses-01")
_old.parent.mkdir(parents=True)
_old.write_text('{"status": "done"}')
_saved = (FM._runs, F.session_features)
FM._runs = lambda ds, root, sub, ses, drop_run=None: _rns
F.session_features = lambda runs: (_trs, np.zeros((len(_trs), 3)))
try:
    FM.run_session("ds003523", "s", "ses-01", "/nonexistent", _out)
    _rs_raised = False
except ValueError:
    _rs_raised = True
except Exception:  # 其他异常不算「回读拦下」
    _rs_raised = False
FM._runs, F.session_features = _saved
expect("run_session-readback-no-output", _rs_raised and not _old.exists()
       and not any(_old.parent.iterdir()))
_sh.rmtree(_out)
_sh.rmtree(_rbdir)

# 旧汇总在本次失败时不得残留（Codex m15-formal-v3 第 10 条）：校准文件损坏 → 旧 out.json、exclusions.tsv 都被清掉
_root = _world()
(_root / FM.ROUNDS_CERT).write_text(_json.dumps(CR.certificate(_root)))
FM.aggregate(_root / "", _root / "wcal.json", _root / "out.json")
(_root / "wcal.json").write_text("{broken")
try:
    FM.aggregate(_root / "", _root / "wcal.json", _root / "out.json")
except Exception:
    pass
expect("formal-stale-output-cleared", not (_root / "out.json").exists() and not (_root / "exclusions.tsv").exists())
_sh.rmtree(_root)

# 单个校验函数的直接测试：有效记录通过、只坏一处的记录被拒（--mutate 把这些函数置空，「被拒」各项应全部失败）
import copy as _copy  # noqa: E402


def _mod(base, **kw):
    r = _copy.deepcopy(base)
    for k, v in kw.items():
        if "." in k:
            a, b = k.split(".")
            r[a][b] = v
        else:
            r[k] = v
    return r


_good = _rec("ds004117", _s0, "ses-01")
_kexcl = _mod(_good, status="excluded", reason="k=2 < 4", k=2, per_segment_LH=[[12, 12], [12, 12], [12, 12], [2, 3]],
              n_usable={"L": 38, "H": 39})
def _balbad(fn):
    r = _copy.deepcopy(_good)
    fn(r["balance"])
    return r


_UNIT = [  # (校验名, 调用方式, 有效输入, 坏输入, 名称)
    ("check_values", lambda f, r: f(r), _good, _mod(_good, **{"auc.B|shuffled": float("nan")}), "nonfinite"),
    ("check_values", lambda f, r: f(r), _good, {**_good, "perm": {k: 0.5 for k in _keys[:-1]}}, "perm-key-missing"),
    ("check_values", lambda f, r: f(r), _good,
     _mod(_good, **{"auc.B|shuffled": 1.2, "auc.delta|shuffled": 0.6}), "auc-out-of-range"),
    ("check_values", lambda f, r: f(r), _good, _mod(_good, **{"perm.T|blockpair": -0.1}), "perm-out-of-range"),
    ("check_values", lambda f, r: f(r), _good, _mod(_good, **{"auc.B|blockpair": True}), "bool-as-number"),
    ("check_structure", lambda f, r: f(r), _kexcl, _mod(_kexcl, reason="usable L=4 H=4 < 20"), "wrong-reason"),
    ("check_structure", lambda f, r: f(r), _good, _mod(_good, k=10), "k-mismatch"),
    ("check_structure", lambda f, r: f(r), _good, _mod(_good, n_trials=40), "segment-overfull"),
    ("check_structure", lambda f, r: f(r), _good, _mod(_good, n_usable={"L": 48}), "evidence-malformed"),
    ("check_structure", lambda f, r: f(r), _good, _mod(_good, status="excluded", reason="k=12 < 4"), "excluded-but-ok"),
    ("check_structure", lambda f, r: f(r), _kexcl, _mod(_kexcl, status="done"), "done-but-k<4"),
    ("check_identity", lambda f, r: f(r, "ds004117", _s0, "ses-01", None), _good, _mod(_good, session="ses-02"), "id"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["B"].pop()), "balance-missing-rep"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["C"][3].update(prev_L=0.9)), "balance-prev-sum"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["T"][0].update(idx=float("nan"))), "balance-nonfinite"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b.pop("T")), "balance-construction-missing"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["B"][0].update(rel_pos=1.5)), "balance-out-of-range"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["B"][1].pop("run_edge")), "balance-field-missing"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["C"][0].update(idx=True)), "balance-bool"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["C"][0].update(idx="70")), "balance-str"),
    ("check_balance", lambda f, r: f(r), _good,
     _balbad(lambda b: b["T"][2].update(prev_L=-0.1, prev_O=0.7)), "balance-prev-negative"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["T"][5].update(run_edge=-1.0)), "balance-run-edge-neg"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["B"][7].update(idx=150.0)), "balance-idx-too-big"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["B"][7].update(runs={"1": 47})), "balance-run-sum"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["C"][7].update(runs={"r1": 48})), "balance-run-key"),
    ("check_balance", lambda f, r: f(r), _good, _balbad(lambda b: b["C"][7].update(runs={})), "balance-run-empty"),
    ("check_fingerprint", lambda f, r: f(r, _FP), _good, _mod(_good, N_PERM=10), "n_perm"),
]


def _rejects(fn, call, r):
    try:
        call(fn, r)
    except FM.JobError:
        return True
    return False


for _name, _call, _ok, _badr, _tag in _UNIT:
    _f = getattr(FM, _name)
    expect(f"unit-{_name}-{_tag}-accepts-valid", not _rejects(_f, _call, _ok))
    expect(f"unit-{_name}-{_tag}-rejects", _rejects(_f, _call, _badr))

_CASES = [  # (名称, 改坏方式, 应由哪个校验拦, 报错原文片段)
    ("missing-file", lambda root: FM.session_file(root, "ds004117", _s0, "ses-01").unlink(), "check_present", "missing session"),
    ("dev-leak", lambda root: _put(root, _rec("ds004117", _dev, "ses-01")), "check_directory", "unexpected files"),
    ("renamed-copy", _rename, "check_directory", "unexpected files"),
    ("identity", _bad("subject", _s1), "check_identity", "record identity"),
    ("drop-run-in-main", _bad("drop_run", 1), "check_identity", "record identity"),
    ("old-version", _bad("fingerprint", "0" * 64), "check_fingerprint", "fingerprint"),
    ("fewer-reps", _bad("R_REPS", 5), "check_fingerprint", "fingerprint"),
    ("excluded-without-cause", _bad("status", "excluded"), "check_structure", "contradicts structure"),
    ("delta-mismatch", _bad_delta, "check_values", "delta != B - C"),
    ("bad-status", _bad("status", "ok"), "check_values", "bad status"),
]
for _name, _edit, _check, _msg in _CASES:
    _res, _e = _run(_edit)
    expect(f"formal-{_name} got={_e}", _e is not None and _e.startswith("JobError") and _msg in _e)
    if "--mutate" not in sys.argv:  # 逐项变异：只置空这一个校验
        _orig = getattr(FM, _check)
        setattr(FM, _check, lambda *a, **k: None)
        _res, _e = _run(_edit)
        expect(f"formal-mutate-{_name}-{_check} still={_e}", _e is None or _msg not in _e)
        setattr(FM, _check, _orig)

# ---- DEVIATIONS 第 2 条（v1.10）：EEGLAB 空 chaninfo 读入修复；清单内通道表不符记 unreadable；首轮—重跑一致性 ----
import mne  # noqa: E402
import scipy.io as _sio  # noqa: E402
import threading as _thr  # noqa: E402
import hashlib as _hl  # noqa: E402
from mne.io.eeglab import eeglab as _EE  # noqa: E402

_orig_clm = _EE._check_load_mat
_rawx = mne.io.RawArray(np.random.default_rng(7).standard_normal((4, 300)) * 1e-5,
                        mne.create_info([f"E{i}" for i in range(4)], 100.0, "eeg"), verbose="error")
_set_ok = _td / "ok.set"
mne.export.export_raw(_set_ok, _rawx, fmt="eeglab", verbose="error")


def _set_variant(name, chaninfo):
    m = _sio.loadmat(_set_ok, appendmat=False)
    m = {k: v for k, v in m.items() if not k.startswith("__")}
    m["chaninfo"] = chaninfo
    q = _td / name
    _sio.savemat(q, m, appendmat=False)
    return q


_set_empty = _set_variant("empty.set", np.array([], dtype=np.uint8))  # 与 sub-050/058 ses-02 同形
_set_struct = _set_variant("struct.set", {"plotrad": 0.5, "nosedir": "+X"})
_set_nonempty = _set_variant("nonempty.set", np.array([1, 2, 3], dtype=np.uint8))
_set_str = _set_variant("str.set", "abc")
_set_f64 = _set_variant("f64.set", np.zeros((0,), dtype=np.float64))


def _err(fn):
    try:
        fn()
        return None
    except Exception as e:
        return type(e).__name__


expect("eeglab-empty-chaninfo-bug-present",  # 前提：锁定的 mne 确有此缺陷；没有了要重新评估修复
       _err(lambda: mne.io.read_raw_eeglab(_set_empty, preload=True, verbose="error")) == "AttributeError")
for _nm, _q in (("ok", _set_ok), ("empty", _set_empty), ("struct", _set_struct)):
    try:
        _r = F.read_eeglab(_q)
        expect(f"eeglab-read-{_nm}", _r.ch_names == _rawx.ch_names and _r.info["sfreq"] == 100.0
               and np.allclose(_r.get_data(), _rawx.get_data(), rtol=0, atol=1e-9))
    except Exception as _e:
        expect(f"eeglab-read-{_nm} {type(_e).__name__}", False)
    expect(f"eeglab-restored-{_nm}", _EE._check_load_mat is _orig_clm and not F._EEGLAB_LOCK.locked())
for _nm, _q in (("ok", _set_ok), ("struct", _set_struct)):  # 原先能读的文件：输出与直接调用 mne 逐位相同
    _a, _b = F.read_eeglab(_q), mne.io.read_raw_eeglab(_q, preload=True, verbose="error")
    expect(f"eeglab-identical-{_nm}", np.array_equal(_a.get_data(), _b.get_data()) and _a.ch_names == _b.ch_names
           and np.array_equal(_a.times, _b.times) and _a.get_channel_types() == _b.get_channel_types())
# 其他非字典表示不被清空：与直接调用 mne 报同一类错误
for _nm, _q in (("nonempty-uint8", _set_nonempty), ("str", _set_str), ("empty-float64", _set_f64)):
    _direct = _err(lambda: mne.io.read_raw_eeglab(_q, preload=True, verbose="error"))
    expect(f"eeglab-other-nondict-untouched-{_nm} direct={_direct}",
           _direct is not None and _err(lambda: F.read_eeglab(_q)) == _direct)
    expect(f"eeglab-restored-after-{_nm}", _EE._check_load_mat is _orig_clm and not F._EEGLAB_LOCK.locked())
expect("eeglab-missing-raises", _err(lambda: F.read_eeglab(_td / "nope.set")) in ("FileNotFoundError", "OSError"))
expect("eeglab-restored-after-error", _EE._check_load_mat is _orig_clm and not F._EEGLAB_LOCK.locked())
# 嵌套/并发：锁被占用时拒绝；原函数被别处换掉时拒绝
F._EEGLAB_LOCK.acquire()
expect("eeglab-nested-refused", _err(lambda: F.read_eeglab(_set_ok)) == "RuntimeError")
F._EEGLAB_LOCK.release()
_EE._check_load_mat = lambda *a, **k: _orig_clm(*a, **k)
expect("eeglab-foreign-patch-refused", _err(lambda: F.read_eeglab(_set_ok)) == "RuntimeError")
_EE._check_load_mat = _orig_clm
_gate, _entered, _seen = _thr.Event(), _thr.Event(), []


def _slow(*a, **k):  # 第一个调用进入读入中途后停住，主线程确认已进入再发起第二个调用
    _entered.set()
    _gate.wait(10)
    return _orig_clm(*a, **k)


F._CLM_ORIG, _keep = _slow, F._CLM_ORIG
_EE._check_load_mat = _slow
_t = _thr.Thread(target=lambda: _seen.append(_err(lambda: F.read_eeglab(_set_ok))))
try:
    _t.start()
    _in = _entered.wait(10)
    _second = _err(lambda: F.read_eeglab(_set_ok))
finally:
    _gate.set()
    _t.join(20)
    F._CLM_ORIG = _keep
    _EE._check_load_mat = _orig_clm
expect(f"eeglab-concurrent-refused entered={_in} second={_second} first={_seen}",
       _in and _second == "RuntimeError" and _seen == [None] and not _t.is_alive()
       and not F._EEGLAB_LOCK.locked() and _EE._check_load_mat is _orig_clm)
_srcs = {f: (Path(FM.HERE) / f).read_text() for f in ("features.py", "prerun.py", "formal.py", "constructions.py")}
expect("eeglab-single-entry-in-4-production-modules", sum(t.count("read_raw_eeglab(") for t in _srcs.values()) == 1
       and "read_raw_eeglab(" in _srcs["features.py"].split("def read_eeglab", 1)[1].split("\ndef ", 1)[0])

# 通道表不符 → 只有冻结清单内、哈希一致的会话写 unreadable；其余停下（JobError，不写文件）
_CH64 = ("Fp1 Fz F3 F7 FT9 FC5 FC1 C3 TP9 CP5 CP1 Pz P3 P7 O1 Oz O2 P4 P8 TP10 CP6 CP2 Cz C4 FT10 FC6 FC2 F4 F8 Fp2 "
         "AF7 AF3 AFz F1 F5 FT7 FC3 FCz C1 C5 TP7 CP3 P1 P5 PO7 PO3 POz PO4 PO8 P6 P2 CPz CP4 TP8 C6 C2 FC4 FT8 F6 "
         "F2 AF4 AF8 VEOG EKG").split()
_CH64_TXT = "name\ttype\tunits\n" + "".join(f"{n}\tn/a\tn/a\n" for n in _CH64)
_SHA64 = FM.UNREADABLE["ds003523"]["sub-023/ses-03"]["channels_tsv_sha256"]
expect("unreadable-manifest-content", _hl.sha256(_CH64_TXT.encode()).hexdigest() == _SHA64
       and sorted(FM.UNREADABLE["ds003523"]) == ["sub-023/ses-03", "sub-050/ses-03", "sub-072/ses-03"])


def _chworld(sub, ses, text):
    root, out = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
    d = root / sub / ses / "eeg"
    d.mkdir(parents=True)
    (d / f"{sub}_{ses}_task-VisualWorkingMemory_channels.tsv").write_text(text)
    return root, out


_uroot, _uout = _chworld("sub-023", "ses-03", _CH64_TXT)
try:
    _ur = FM.run_session("ds003523", "sub-023", "ses-03", _uroot, _uout)
    _uj = _json.load(open(FM.session_file(_uout, "ds003523", "sub-023", "ses-03")))
    expect("unreadable-written", _ur["status"] == "unreadable" and _uj == _ur and _uj["channels_tsv_sha256"] == _SHA64
           and _uj["n_rows"] == 64 and _uj["reason_code"] == "channel_set_mismatch"
           and not any(f in _uj for f in FM.STRUCTURE_FIELDS))
    CR._check(_uj, ("ds003523", "sub-023", "ses-03", None), _FP)
except Exception as _e:
    expect(f"unreadable-written {type(_e).__name__}: {_e}", False)
_ugood = {"dataset": "ds003523", "subject": "sub-023", "session": "ses-03", "drop_run": None, "status": "unreadable",
          "reason_code": "channel_set_mismatch", "n_rows": 64, "error": "unexpected channel set in x: 64 rows",
          "channels_tsv_sha256": _SHA64, "fingerprint": _FP, "R_REPS": K.R_REPS, "N_PERM": K.N_PERM}
expect("unreadable-written-matches-reference", "_uj" in dir() and {k: v for k, v in _uj.items() if k != "error"}
       == {k: v for k, v in _ugood.items() if k != "error"})
_sh.rmtree(_uroot)
_sh.rmtree(_uout)
for _tag, _sub, _ses, _txt in (("not-in-manifest", "sub-013", "ses-03", _CH64_TXT),  # 清单外会话
                               ("other-content", "sub-023", "ses-03", _CH64_TXT.replace("CPz", "CPZ"))):  # 内容不同
    _uroot, _uout = _chworld(_sub, _ses, _txt)
    try:
        FM.run_session("ds003523", _sub, _ses, _uroot, _uout)
        expect(f"unreadable-{_tag}-stops", False)
    except FM.JobError:
        expect(f"unreadable-{_tag}-no-file", not FM.session_file(_uout, "ds003523", _sub, _ses).exists())
    except Exception as _e:
        expect(f"unreadable-{_tag}-stops {type(_e).__name__}", False)
    _sh.rmtree(_uroot)
    _sh.rmtree(_uout)
_uroot, _uout = _chworld("sub-023", "ses-03", "name\ttype\tunits\n" + "".join(
    f"E{i}\tn/a\tn/a\n" for i in range(63)) + "VEOG\tn/a\tn/a\nEKG\tn/a\tn/a\n")
expect("other-read-error-raises", _err(lambda: FM.run_session("ds003523", "sub-023", "ses-03", _uroot, _uout))
       == "FileNotFoundError" and not FM.session_file(_uout, "ds003523", "sub-023", "ses-03").exists())
_sh.rmtree(_uroot)
_sh.rmtree(_uout)

_normal = _rec("ds003523", "sub-030", "ses-01")
_forged = {k: v for k, v in _normal.items() if k not in FM.STRUCTURE_FIELDS + ("auc", "perm", "balance")}
_forged.update(status="unreadable", reason_code="channel_set_mismatch", n_rows=64, error="x", channels_tsv_sha256=_SHA64)
for _name, _badr, _tag in (
        ("check_values", _forged, "normal-session-forged"),  # 清单外会话伪记 unreadable
        ("check_values", {**_ugood, "channels_tsv_sha256": "a" * 64}, "wrong-sha"),
        ("check_values", {**_ugood, "subject": "sub-050", "session": "ses-02"}, "identity-sha-mismatch"),
        ("check_values", {**_ugood, "dataset": "ds004117"}, "wrong-ds"),
        ("check_values", {**_ugood, "reason_code": "other"}, "reason-code"),
        ("check_values", {**_ugood, "n_rows": 63}, "n-rows"),
        ("check_values", {**_ugood, "n_rows": True}, "n-rows-bool"),
        ("check_values", {**_ugood, "n_rows": 64.0}, "n-rows-float"),
        ("check_values", {**_ugood, "auc": {}}, "with-auc"),
        ("check_values", {**_ugood, "drop_run": 1}, "drop-run"),
        ("check_structure", {**_ugood, "k": None}, "with-k"),
        ("check_structure", {**_ugood, "n_usable": {"L": 0, "H": 0}}, "with-counts")):
    _f = getattr(FM, _name)
    expect(f"unit-{_name}-unreadable-{_tag}-accepts-valid", not _rejects(_f, lambda f, r: f(r), _ugood))
    expect(f"unit-{_name}-unreadable-{_tag}-rejects", _rejects(_f, lambda f, r: f(r), _badr))

_res, _e = _run(lambda root: _put(root, dict(_ugood)))
_d3 = _res and _res["ds003523"]
expect(f"formal-unreadable-in-denominator {_e}", _e is None and _d3["gates"]["done_sessions"] == [164, 165]
       and _d3["gates"]["valid_subjects"] == [54, 55] and "sub-023" not in _d3["main"]["subjects"]
       and _d3["unreadable_sessions"] == [["sub-023", "ses-03", "channel_set_mismatch", _SHA64]]
       and _d3["unreadable_by_session"] == {"ses-01": 0, "ses-02": 0, "ses-03": 1}
       and _d3["failed_sessions"] == [] and "sub-023" in _d3["descriptive_remaining_sessions"]["subjects"])

# 汇总前置凭据：缺、判不一致、凭据后文件被改/增/删都拒绝
for _tag, _post in (
        ("missing", lambda root: (root / FM.ROUNDS_CERT).unlink()),
        ("not-ok", lambda root: (root / FM.ROUNDS_CERT).write_text(_json.dumps(
            {**_json.load(open(root / FM.ROUNDS_CERT)), "ok": False}))),
        ("file-changed", lambda root: _put(root, _rec("ds004117", _s0, "ses-01", d=0.3))),
        ("file-added", lambda root: (root / "ds004117" / "x.json").write_text("{}")),
        ("file-removed", lambda root: FM.session_file(root, "ds004117", _s0, "ses-01").unlink()),
        ("comparer-hash", lambda root: (root / FM.ROUNDS_CERT).write_text(_json.dumps(
            {**_json.load(open(root / FM.ROUNDS_CERT)), "compare_rounds_sha256": "0" * 64})))):
    _res, _e = _run(post=_post)
    expect(f"rounds-cert-{_tag} got={_e}", _e is not None and _e.startswith("JobError") and "certificate" in _e)

# compare_rounds：合成首轮与重跑（首轮清单在临时文件里）
_R = CR.roster()


def _rounds(edit_first=None, edit_rerun=None, new=None):
    a, b = Path(tempfile.mkdtemp()), Path(tempfile.mkdtemp())
    for r in (a, b):
        for ds in FM.SESSIONS:
            (r / ds).mkdir()
    newst = dict(CR.NEW_STATUS, **(new or {}))
    for rel, (ds, s, ses, run) in _R.items():
        i = sorted(_R).index(rel)
        base = _rec(ds, s, ses, d=0.001 * (i % 7), drop_run=run)
        if rel in newst:
            st = newst[rel]
            if st == "unreadable":
                rec = {**_ugood, "subject": s, "session": ses}
            else:
                rec = _rec(ds, s, ses, st, drop_run=run)
            _json.dump(rec, open(b / rel, "w"))
            continue
        _json.dump({**base, "fingerprint": "v19"}, open(a / rel, "w"))
        _json.dump(base, open(b / rel, "w"))
    if edit_first:
        edit_first(a)
    man = Path(tempfile.mkdtemp()) / "m.sha256"
    man.write_text("".join(f"{CR._sha(a / rel)}  {rel}\n" for rel in sorted(_R) if rel not in CR.NEW_STATUS
                           and (a / rel).exists()))
    if edit_rerun:
        edit_rerun(a, b, man)
    rep = CR.compare(a, b, man)
    for r in (a, b, man.parent):
        _sh.rmtree(r)
    return rep


_r0 = _rounds()
expect(f"rounds-ok {(_r0['errors'][:2], _r0['differing'][:2])}", _r0["ok"] and _r0["n_common_compared"] == len(_R) - 5)
_c0 = sorted(r for r in _R if r not in CR.NEW_STATUS)[0]
_c4117 = sorted(r for r in _R if r.startswith("ds004117/") and "drop" not in r)[0]
_drop = sorted(r for r in _R if "drop-run" in r)[0]


def _set(root, rel, **kw):
    r = _json.load(open(root / rel))
    for k, v in kw.items():
        if "." in k:
            x, y = k.split(".")
            r[x][y] = v
        else:
            r[k] = v
    _json.dump(r, open(root / rel, "w"))


def _bump(eps):
    def f(a, b, man):
        r = _json.load(open(b / _c4117))
        for v in K.CVS:
            r["auc"][f"B|{v}"] += eps
            r["auc"][f"delta|{v}"] = r["auc"][f"B|{v}"] - r["auc"][f"C|{v}"]
        _json.dump(r, open(b / _c4117, "w"))
    return f


_RC = [  # (名称, 首轮改动, 重跑改动, 期望 ok, 报告里应出现的原因)
    ("common-missing-both", lambda a: (a / _c0).unlink(), lambda a, b, m: (b / _c0).unlink(), False, "first-manifest-roster"),
    ("rerun-dataset-missing", None, lambda a, b, m: [p.unlink() for p in (b / "ds004117").glob("*")], False,
     "rerun-files-vs-roster"),
    ("rerun-drop-run-missing", None, lambda a, b, m: (b / _drop).unlink(), False, "rerun-files-vs-roster"),
    ("first-empty", lambda a: [p.unlink() for ds in FM.SESSIONS for p in (a / ds).glob("*")], None, False,
     "first-manifest-roster"),
    ("first-hash-changed", None, lambda a, b, m: _set(a, _c0, extra=1), False, "first-hash"),
    ("first-extra-file", None, lambda a, b, m: (a / "ds004117" / "zz.json").write_text("{}"), False,
     "first-files-vs-manifest"),
    ("rerun-extra-file", None, lambda a, b, m: (b / "ds004117" / "zz.json").write_text("{}"), False,
     "rerun-files-vs-roster"),
    ("common-record-malformed", None, lambda a, b, m: _set(b, _c0, status="ok"), False, "bad status"),
    ("int-vs-float", None, lambda a, b, m: _set(b, _c0, k=12.0), False, '"k"'),  # 结构校验按值放过 12.0，比较须按类型拦
    ("int-as-float-structure", None, lambda a, b, m: _set(b, _c0, n_trials=150.0), False, "structure evidence malformed"),
    ("value-diff", None, _bump(1e-6), False, "auc.B|"),
    ("tol-inside", None, _bump(5e-10), True, None),
    ("tol-outside", None, _bump(2e-9), False, "auc.B|"),
    ("balance-tol-inside", None, lambda a, b, m: _set(b, _c4117, **{"balance.B": [
        dict(e, rel_pos=e["rel_pos"] + 1e-10) for e in _json.load(open(b / _c4117))["balance"]["B"]]}), True, None),
    ("first-fingerprints-differ", lambda a: _set(a, _c0, fingerprint="other"), None, False, "first-fingerprints-differ"),
]
for _name, _ef, _er, _want, _why in _RC:
    _rp = _rounds(_ef, _er)
    _txt = _json.dumps(_rp, ensure_ascii=False)
    expect(f"rounds-{_name} ok={_rp['ok']} want={_want} {_txt[-300:] if _rp['ok'] is not _want else ''}",
           _rp["ok"] is _want and (_why is None or _why in _txt))
    expect(f"rounds-{_name}-no-values", "0.6" not in _txt)
if "--mutate" not in sys.argv:  # 逐项独立变异（容器 Codex m15-v110b 第 4 条）：每次只置空一层，目标用例须翻转
    _cv = FM.check_values
    FM.check_values = lambda rec: None
    expect("mutate-only-check_values-forged-unreadable-accepted",
           not _rejects(FM.check_values, lambda f, r: f(r), _forged))
    FM.check_values = _cv
    _crd = FM.check_rounds
    FM.check_rounds = lambda out_root: None
    _res, _e = _run(post=lambda root: (root / FM.ROUNDS_CERT).unlink())
    expect(f"mutate-only-check_rounds-missing-cert-aggregates {_e}", _e is None)
    FM.check_rounds = _crd
    _ec = F._empty_chaninfo
    F._empty_chaninfo = lambda x: False
    expect("mutate-only-reader-fix-empty-fails", _err(lambda: F.read_eeglab(_set_empty)) == "AttributeError")
    F._empty_chaninfo = _ec
    expect("mutate-restored", FM.check_values is _cv and FM.check_rounds is _crd and F._empty_chaninfo is _ec)
if "--mutate" not in sys.argv:  # 逐项变异：只把比较函数置空，差异类用例必须翻转为「通过」
    _fd = CR.first_diff
    CR.first_diff = lambda a, b, path="", tol_ok=False: None
    for _name, _ef, _er, _want, _why in _RC:
        if _name in ("value-diff", "tol-outside", "int-vs-float"):
            expect(f"rounds-mutate-first_diff-{_name}", _rounds(_ef, _er)["ok"] is True)
    CR.first_diff = _fd
for _rel, _st in CR.NEW_STATUS.items():  # 每次只把一例改成另一种合规状态
    _wrong = {"unreadable": "done", "done": "excluded", "excluded": "done"}[_st]
    _rp = _rounds(new={_rel: _wrong})
    expect(f"rounds-new-status-wrong-{_rel}", not _rp["ok"] and [e for e in _rp["errors"]
                                                                if e[0] == "new-session-status" and e[1] == _rel])
expect("rounds-k-exact", CR.first_diff({"k": 6}, {"k": 6.0000000001}) == "k"
       and CR.first_diff({"auc": {"x": 0.5}}, {"auc": {"x": 0.5 + 5e-10}}) is None
       and CR.first_diff({"readback": [0.5]}, {"readback": [0.5 + 5e-10]}) == "readback[0]"
       and CR.first_diff({"auc": {"x": float("inf")}}, {"auc": {"x": float("inf")}}) == "auc.x<nonfinite>")

if FAIL:
    print("FAIL", FAIL)
    sys.exit(1)
print("all passed")
