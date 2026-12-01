"""M15 正式驱动（登记第 3.4、5、6、7 节；v1.6 冻结前清单「正式驱动」一项）。

两个子命令：
  python formal.py run <数据集> <被试> <会话> <数据根目录> <输出根目录> [--drop-run N]
      先删掉同名旧结果，再读 EEG → 标越界 → 结构准入（拟合前）→ 3 构造 × 2 CV × 20 重复 + 置换 → 原子写
      <输出根目录>/<数据集>/<被试>_<会话>[_drop-run-N].json。
      状态有四种：excluded（结构不合格，附可复核的计数）、done（全部完成）、failed（可复现的完整性错误：
      不收敛、非有限、决策值全同等，原文记在 error）、unreadable（ds003523 channels.tsv 通道集合与冻结要求不符，
      输入层面的确定性问题，不读 EEG；记通道表哈希，计入固定分母、记未完成，DEVIATIONS 第 2 条）。
      文件读不到、进程被杀不写文件，由调用方按系统错误重试（第 7 节）。
      每条记录带指纹（代码、名单、依赖版本、登记次数常量），汇总只接受与当前代码指纹一致的记录。
  python formal.py aggregate <输出根目录> <wcal_results.json> <结果 json>
      只按规范路径读应有的会话文件；目录里多出任何文件、身份不符、指纹不符、缺文件都是作业错误（抛出），
      不能当作排除。之后：被试 Δ（会话简单均值）→ 完整性（judge.check_complete）→ 区间与判定 → 置换诊断
      → 描述性版本与敏感性；完整性不足的数据集写「数据不全」，不出判定。另写 exclusions.tsv。
"""
import csv
import hashlib
import json
import os
import sys
from pathlib import Path

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import constructions as K  # noqa: E402
import features as F  # noqa: E402
import judge as J  # noqa: E402
import prerun as PR  # noqa: E402

SESSIONS = {"ds003523": ("ses-01", "ses-02", "ses-03"), "ds004117": ("ses-01",)}
FLAGGED_SESSIONS = {"ds003523": {("sub-075", "ses-01"), ("sub-079", "ses-03"), ("sub-086", "ses-01")}}
FLAGGED_RUNS = {"ds004117": {("sub-010", 1), ("sub-022", 4)}}  # 敏感性：剔除这些 run 后重算（第 2 节）
N_BOOT = 10_000
QUESTIONS = {"Q1": "shuffled", "Q2": "blockpair"}
PARTICIPANTS = {"ds003523": "admission/cache/ds003523__participants.tsv"}  # Group：0 = mTBI，1 = 对照（participants.json）
GROUPS = {"0": "mTBI", "1": "Control"}
FINGERPRINT_FILES = ("formal.py", "constructions.py", "features.py", "prerun.py", "judge.py", "SUBJECT_LISTS.json",
                     PARTICIPANTS["ds003523"], "UNREADABLE_v110.json", "compare_rounds.py", "FIRST_ROUND_v19.sha256")
UNREADABLE = json.load(open(HERE / "UNREADABLE_v110.json"))  # DEVIATIONS 第 2 条：唯一允许 unreadable 的会话与通道表哈希
ROUNDS_CERT = "ROUNDS_OK.json"  # compare_rounds.py 通过后写在重跑输出根；aggregate 先核它（DEVIATIONS 第 2 条）
STRUCTURE_FIELDS = ("k", "n_trials", "n_usable", "per_segment_LH", "readback_trials", "n_eeg_channels", "runs")
BALANCE_FIELDS = ("rel_pos", "prev_L", "prev_H", "prev_O", "prev_none", "run_edge", "idx")  # 另有 runs（run 号 → 入选数）
N_READBACK = 3
AUC_KEYS = {f"{c}|{v}" for c in K.CONSTRUCTIONS for v in K.CVS}


class JobError(ValueError):
    """结果集本身有问题（缺文件、混入、版本不符、记录不自洽）：不能下结论，也不能当作「数据不全」。"""


def fingerprint():
    import mne
    import scipy
    import sklearn
    h = hashlib.sha256()
    for f in FINGERPRINT_FILES:
        h.update(f.encode() + b"\0" + (HERE / f).read_bytes() + b"\0")
    h.update(json.dumps({"numpy": np.__version__, "scipy": scipy.__version__, "sklearn": sklearn.__version__,
                         "mne": mne.__version__, "R_REPS": K.R_REPS, "N_PERM": K.N_PERM, "N_FOLDS": K.N_FOLDS,
                         "K_MIN": K.K_MIN}, sort_keys=True).encode())
    return h.hexdigest()


def session_file(out_root, ds, sub, ses, drop_run=None):
    tail = f"_drop-run-{drop_run}" if drop_run is not None else ""
    return Path(out_root) / ds / f"{sub}_{ses}{tail}.json"


def _dump_atomic(obj, p):
    p = Path(p)
    tmp = p.with_name(p.name + ".tmp")
    with open(tmp, "w") as f:
        json.dump(obj, f, indent=1, ensure_ascii=False, allow_nan=False)
    tmp.replace(p)  # 原子落盘：半截文件不会被当成结果


def _runs(ds, root, sub, ses, drop_run=None):
    if ds == "ds003523":
        if drop_run is not None:
            raise ValueError("drop-run only applies to ds004117")
        runs = PR.runs_003523(root, sub, ses)
    else:
        runs = PR.runs_004117(root, sub)
        if drop_run is not None:
            keep = [r for r in runs if f"_run-{drop_run}_" not in Path(r[0]).name]
            if len(keep) != len(runs) - 1:
                raise ValueError(f"{sub}: run {drop_run} not found exactly once")
            runs = keep
    for p, _, _ in runs:
        if not Path(p).exists():
            raise FileNotFoundError(p)  # 作业错误，不能落进排除
    return runs


def _structure_evidence(trials):
    return {"n_usable": {c: sum(1 for t in trials if t["usable"] and t["cond"] == c) for c in ("L", "H")},
            "per_segment_LH": [[sum(1 for i in seg if trials[i]["usable"] and trials[i]["cond"] == c)
                                for c in ("L", "H")] for seg in K.segments(len(trials))]}


_RB_COND = {"ds003523": ("value", {"S  1": "L", "S  3": "H"}), "ds004117": ("memory_cond", {"3": "L", "7": "H"})}


def readback(ds, trials, runs, key3):
    """第 7 节「标签与试次 ID 对位（抽查 3 个试次回读事件表）」：按种子抽 3 个可用试次，以试次表里的事件表身份
    src_id 为锚（ds003523：第 src_id 个 Stim Onset 行；ds004117：trial 列 == src_id 的全部行），不经 features 的
    解析，直接从事件表重建该试次的 onset、条件、bad 状态，与试次表比较；同时核对该试次在会话序列里的位置
    （run 号、run 内序号）。任一不符是实现错误：直接抛出、不写结果文件（作业错误，不当作排除或 failed）。
    检查范围：标签/onset 与事件表试次身份的对位；不核对特征矩阵行（行与试次在同一循环里按序追加）。"""
    usable = [i for i, t in enumerate(trials) if t["usable"]]
    rng = np.random.default_rng(K.seed(*key3, "readback"))
    pick = sorted(int(i) for i in rng.choice(np.array(usable), size=min(N_READBACK, len(usable)), replace=False)) \
        if usable else []
    col, cmap = _RB_COND[ds]
    for i in pick:
        t = trials[i]
        ev = str(runs[t["run"]][0])
        if not ev.endswith("_eeg.set"):
            raise ValueError(f"readback: unexpected file name {ev}")
        with open(ev[: -len("_eeg.set")] + "_events.tsv", newline="") as f:
            rows = list(csv.DictReader(f, delimiter="\t"))
        sid = t["src_id"]
        if ds == "ds003523":
            stim = [r for r in rows if r["trial_type"].startswith("Stim Onset")]
            if not (isinstance(sid, int) and 0 <= sid < len(stim)):
                raise ValueError(f"readback: src_id {sid!r} out of range {key3} trial {i}")
            onset, cond, bad, pos = float(stim[sid]["onset"]), cmap.get(stim[sid][col]), False, sid
        else:
            mine = [r for r in rows if r["trial"] == str(sid)]
            dash = [r for r in mine if r["event_type"] == "show_dash"]
            ids = sorted({int(r["trial"]) for r in rows if r["trial"] not in ("0", "n/a", "")})
            if not mine or not dash or sid not in ids:
                raise ValueError(f"readback: trial id {sid!r} not found {key3} trial {i}")
            onset, cond = float(dash[-1]["onset"]), cmap.get(mine[0][col])
            bad, pos = any(r.get("task_role") == "bad_trial" for r in mine), ids.index(sid)
        if onset != t["onset"] or cond != t["cond"] or bad != t["bad"] or bad or pos != t["pos_in_run"]:
            raise ValueError(f"readback mismatch {key3} trial {i}: src_id {sid} onset {onset} vs {t['onset']}, "
                             f"cond {cond} vs {t['cond']}, bad {bad}, pos {pos} vs {t['pos_in_run']}")
        if i > 0 and trials[i - 1]["run"] == t["run"] and trials[i - 1]["pos_in_run"] != pos - 1:
            raise ValueError(f"readback: sequence position mismatch {key3} trial {i}")
    return pick


def run_session(ds, sub, ses, root, out_root, drop_run=None):
    p = session_file(out_root, ds, sub, ses, drop_run)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists():
        p.unlink()  # 重跑先清旧结果：本次中途失败时不会留下上一次的 done
    try:
        runs = _runs(ds, root, sub, ses, drop_run)
    except PR.ChannelSetError as e:  # 只接这一种确定性输入问题；其余读入错误仍抛出，由调用方按作业错误处理
        sha = hashlib.sha256(Path(e.path).read_bytes()).hexdigest()
        man = UNREADABLE.get(ds, {}).get(f"{sub}/{ses}")
        if drop_run is not None or man is None or man["channels_tsv_sha256"] != sha or man["n_rows"] != e.n_rows:
            # 清单外的会话或通道表内容对不上：停下调查，不写结果
            raise JobError(f"unexpected channel-set failure for {ds} {sub} {ses} (not in UNREADABLE_v110.json "
                           f"or channels.tsv sha256 {sha[:12]} differs)") from e
        rec = {"dataset": ds, "subject": sub, "session": ses, "drop_run": drop_run, "status": "unreadable",
               "reason_code": man["reason_code"], "n_rows": e.n_rows, "error": str(e), "channels_tsv_sha256": sha,
               "fingerprint": fingerprint(), "R_REPS": K.R_REPS, "N_PERM": K.N_PERM}
        _dump_atomic(rec, p)
        return rec
    trials, X = F.session_features(runs)
    rb = readback(ds, trials, runs, (ds, sub, ses))
    ok, why, k = K.structure_ok(trials)  # 准入在读 EEG、标越界之后，拟合之前（登记第 2 节 v1.6）
    rec = {"dataset": ds, "subject": sub, "session": ses, "drop_run": drop_run, "k": k,
           "n_trials": len(trials), "n_eeg_channels": sorted({len(r[2]) for r in runs}),
           "runs": [Path(r[0]).name for r in runs], "fingerprint": fingerprint(),
           "R_REPS": K.R_REPS, "N_PERM": K.N_PERM, "readback_trials": rb, **_structure_evidence(trials)}
    if not ok:
        rec.update(status="excluded", reason=why)
    else:
        try:
            res = K.session_aucs(trials, X, (ds, sub, ses), reps=K.R_REPS)
            perm = K.session_perm(trials, X, (ds, sub, ses), n_perm=K.N_PERM)
            rec.update(status="done", auc=res["auc"], perm=perm,
                       balance=K.balance(trials, k, (ds, sub, ses), reps=K.R_REPS))
        except K.IntegrityError as e:
            rec.update(status="failed", error=str(e))
    _dump_atomic(rec, p)
    return rec


# ---- 汇总前的校验：每条一个函数，测试里可以单独置空做变异检验 ----

def check_directory(out_root, ds, allowed):
    """目录里只能有应有的规范文件（含敏感性文件），多出任何东西都是作业错误。"""
    d = Path(out_root) / ds
    present = {p.name for p in d.iterdir()} if d.exists() else set()
    extra = sorted(present - {p.name for p in allowed})
    if extra:
        raise JobError(f"{ds}: unexpected files in result dir: {extra[:10]}")


def check_present(paths):
    missing = [str(p) for p in paths if not p.exists()]
    if missing:
        raise JobError(f"missing session results: {missing[:10]}")


def check_identity(rec, ds, sub, ses, drop_run):
    got = (rec.get("dataset"), rec.get("subject"), rec.get("session"), rec.get("drop_run"))
    if got != (ds, sub, ses, drop_run):
        raise JobError(f"record identity {got} != {(ds, sub, ses, drop_run)}")


def check_fingerprint(rec, fp):
    if rec.get("fingerprint") != fp or rec.get("R_REPS") != K.R_REPS or rec.get("N_PERM") != K.N_PERM:
        raise JobError(f"fingerprint/version mismatch for {rec.get('subject')} {rec.get('session')}")


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_rounds(out_root):
    """汇总前置：compare_rounds.py 必须已对这一批重跑文件判一致（DEVIATIONS 第 2 条）。凭据绑定比较器与首轮清单的
    哈希、以及重跑目录下每个结果文件的哈希；没有凭据、凭据判不一致、或凭据之后文件有增删改，都拒绝汇总。
    这是防误用的前置检查，不是密码学证明（谁都能手写一份凭据）。"""
    p = Path(out_root) / ROUNDS_CERT
    if not p.exists():
        raise JobError("round-consistency certificate missing: run compare_rounds.py first")
    c = json.load(open(p))
    actual = {f"{ds}/{q.name}": _sha(q) for ds in SESSIONS for q in sorted((Path(out_root) / ds).glob("*"))}
    if (c.get("ok") is not True or c.get("compare_rounds_sha256") != _sha(HERE / "compare_rounds.py")
            or c.get("first_manifest_sha256") != _sha(HERE / "FIRST_ROUND_v19.sha256")
            or c.get("rerun_files") != actual):
        raise JobError("round-consistency certificate invalid or stale")


def _nonneg_int(x):
    return isinstance(x, int) and not isinstance(x, bool) and x >= 0


def check_structure(rec):
    """排除与完成都要和记录里的结构计数一致（第 2、3.2 节）：状态、k、理由不能凭空声称。"""
    who = f"{rec.get('subject')} {rec.get('session')}"
    if rec.get("status") == "unreadable":  # 没读 EEG，不该有任何结构计数或 k（DEVIATIONS 第 2 条）
        if any(f in rec for f in STRUCTURE_FIELDS):
            raise JobError(f"unreadable record carries structure fields for {who}")
        return
    nu, seg, n = rec.get("n_usable"), rec.get("per_segment_LH"), rec.get("n_trials")
    if (not _nonneg_int(n) or not isinstance(nu, dict) or set(nu) != {"L", "H"}
            or not all(_nonneg_int(nu[c]) for c in ("L", "H"))
            or not isinstance(seg, list) or len(seg) != K.N_SEG
            or not all(isinstance(s, list) and len(s) == 2 and all(_nonneg_int(x) for x in s) for s in seg)):
        raise JobError(f"structure evidence malformed for {who}")
    seg_len = [len(x) for x in K.segments(n)]
    if (any(a + b > m for (a, b), m in zip(seg, seg_len))
            or [sum(s[0] for s in seg), sum(s[1] for s in seg)] != [nu["L"], nu["H"]]):
        raise JobError(f"structure evidence inconsistent for {who}")
    # 与 constructions.structure_ok 同一分支顺序
    if min(nu["L"], nu["H"]) < 20:
        exp_k, exp_reason = None, f"usable L={nu['L']} H={nu['H']} < 20"
    else:
        exp_k = 2 * (min(min(a, b) for a, b in seg) // 2)
        exp_reason = f"k={exp_k} < {K.K_MIN}" if exp_k < K.K_MIN else None
    if rec.get("k") != exp_k:
        raise JobError(f"k {rec.get('k')} != recomputed {exp_k} for {who}")
    if (rec["status"] == "excluded") != (exp_reason is not None):
        raise JobError(f"status {rec['status']} contradicts structure (L,H={nu}, k={exp_k}) for {who}")
    if rec["status"] == "excluded" and rec.get("reason") != exp_reason:
        raise JobError(f"exclusion reason {rec.get('reason')!r} != {exp_reason!r} for {who}")


def check_values(rec):
    if rec.get("status") not in ("excluded", "done", "failed", "unreadable"):
        raise JobError(f"bad status {rec.get('status')!r}")
    if rec["status"] == "unreadable":  # 必须是冻结清单里的会话，且通道表哈希、行数、原因码与清单一致
        man = UNREADABLE.get(rec.get("dataset"), {}).get(f"{rec.get('subject')}/{rec.get('session')}")
        if (man is None or rec.get("drop_run") is not None
                or rec.get("channels_tsv_sha256") != man["channels_tsv_sha256"]
                or rec.get("reason_code") != man["reason_code"]
                or type(rec.get("n_rows")) is not int or rec["n_rows"] != man["n_rows"]
                or not isinstance(rec.get("error"), str)
                or any(f in rec for f in ("auc", "perm", "balance", "reason"))):
            raise JobError(f"unreadable record not backed by UNREADABLE_v110.json for "
                           f"{rec.get('subject')} {rec.get('session')}")
    if rec["status"] != "done":
        return
    if set(rec.get("auc", {})) != AUC_KEYS | {f"delta|{v}" for v in K.CVS} or set(rec.get("perm") or {}) != AUC_KEYS:
        raise JobError(f"auc/perm keys incomplete for {rec['subject']} {rec['session']}")
    vals = list(rec["auc"].values()) + list(rec["perm"].values())
    if not all(isinstance(x, (int, float)) and not isinstance(x, bool) and np.isfinite(x) for x in vals):
        raise JobError(f"non-finite value for {rec['subject']} {rec['session']}")
    rng_ok = [0 <= rec["auc"][k] <= 1 and 0 <= rec["perm"][k] <= 1 for k in AUC_KEYS]
    rng_ok += [-1 <= rec["auc"][f"delta|{v}"] <= 1 for v in K.CVS]
    if not all(rng_ok):
        raise JobError(f"value out of range for {rec['subject']} {rec['session']}")
    for v in K.CVS:
        if abs(rec["auc"][f"delta|{v}"] - (rec["auc"][f"B|{v}"] - rec["auc"][f"C|{v}"])) > 1e-12:
            raise JobError(f"delta != B - C for {rec['subject']} {rec['session']}")
    check_balance(rec)


def check_balance(rec):
    """平衡诊断（3.5）：每构造 R_REPS 条、字段齐全、有限；比例在 [0,1] 且四类前一试次比例和为 1。"""
    who = f"{rec.get('subject')} {rec.get('session')}"
    b = rec.get("balance")
    if not isinstance(b, dict) or set(b) != set(K.CONSTRUCTIONS):
        raise JobError(f"balance malformed for {who}")
    for c in K.CONSTRUCTIONS:
        if not isinstance(b[c], list) or len(b[c]) != K.R_REPS:
            raise JobError(f"balance malformed for {who}")
        for e in b[c]:
            if not isinstance(e, dict) or set(e) != set(BALANCE_FIELDS) | {"runs"} or not all(
                    isinstance(e[f], (int, float)) and not isinstance(e[f], bool) and np.isfinite(e[f])
                    for f in BALANCE_FIELDS):
                raise JobError(f"balance malformed for {who}")
            pr = [e[f"prev_{x}"] for x in ("L", "H", "O", "none")]
            if (not 0 <= e["rel_pos"] <= 1 or not all(0 <= x <= 1 for x in pr) or abs(sum(pr) - 1) > 1e-9
                    or e["run_edge"] < 0 or e["idx"] < 0 or e["idx"] >= rec["n_trials"]):
                raise JobError(f"balance value out of range for {who}")
            rc = e["runs"]
            if (not isinstance(rc, dict) or not rc or not all(isinstance(x, str) and x.isdigit() for x in rc)
                    or not all(_nonneg_int(v) for v in rc.values()) or sum(rc.values()) != K.N_SEG * rec["k"]):
                raise JobError(f"balance run counts invalid for {who}")


def _load(p, ds, sub, ses, drop_run, fp):
    rec = json.load(open(p))
    check_identity(rec, ds, sub, ses, drop_run)
    check_fingerprint(rec, fp)
    check_values(rec)
    check_structure(rec)
    return rec


def load_sessions(out_root, ds, confirm, fp):
    main = {(sub, ses): session_file(out_root, ds, sub, ses) for sub in confirm for ses in SESSIONS[ds]}
    sens = {(sub, run): session_file(out_root, ds, sub, "ses-01", run)
            for sub, run in FLAGGED_RUNS.get(ds, ()) if sub in confirm}
    check_directory(out_root, ds, list(main.values()) + list(sens.values()))
    check_present(main.values())
    recs = {key: _load(p, ds, key[0], key[1], None, fp) for key, p in main.items()}
    sens_recs = {(sub, run): (_load(p, ds, sub, "ses-01", run, fp) if p.exists() else None)
                 for (sub, run), p in sens.items()}
    return recs, sens_recs


def subject_row(sess):
    """sess: {会话: 记录}（应有会话中参与本口径的那些）。"""
    any_excluded = any(r["status"] == "excluded" for r in sess.values())
    done = {ses: r for ses, r in sess.items() if r["status"] == "done"}
    row = {"sessions": {ses: (r if r["status"] == "done" else None) for ses, r in sess.items()
                        if r["status"] != "excluded"},
           "status": {ses: r["status"] for ses, r in sess.items()},
           "n_done": len(done), "any_excluded": any_excluded}
    for v in K.CVS:
        if done:
            row[f"delta|{v}"] = float(np.mean([r["auc"][f"delta|{v}"] for r in done.values()]))  # 会话简单等权
            for c in K.CONSTRUCTIONS:
                row[f"{c}|{v}"] = float(np.mean([r["auc"][f"{c}|{v}"] for r in done.values()]))
                row[f"perm|{c}|{v}"] = float(np.mean([r["perm"][f"{c}|{v}"] for r in done.values()]))
    return row


def subject_table(recs, ds, subjects, drop=frozenset()):
    out = {}
    for sub in subjects:
        sess = {ses: recs[(sub, ses)] for ses in SESSIONS[ds] if (sub, ses) in recs and (sub, ses) not in drop}
        row = subject_row(sess)
        # 主分析：应有会话全部在场、全部完成、没有结构不合格（第 3.4 节）
        row["valid"] = bool(len(sess) == len(SESSIONS[ds]) and row["n_done"] == len(SESSIONS[ds]))
        out[sub] = row
    return out


def _bootstrap(x, key):
    rng = np.random.default_rng(K.seed(*key))
    x = np.asarray(x, dtype=float)
    means = x[rng.integers(0, len(x), size=(N_BOOT, len(x)))].mean(axis=1)
    a = (1 - J.CONF) / 2
    return [float(np.quantile(means, a)), float(np.quantile(means, 1 - a))]


def summarize(tab, subjects, ds, tag):
    valid = [s for s in subjects if tab[s]["valid"]]
    res = {"n": len(valid), "subjects": valid}
    for q, v in QUESTIONS.items():
        x = [tab[s][f"delta|{v}"] for s in valid]
        if len(x) < 2:
            res[q] = {"label": "数据不全", "n": len(x)}
            continue
        lo, hi = J.t_interval(x)
        res[q] = {"mean": float(np.mean(x)), "sd": float(np.std(x, ddof=1)), "ci": [lo, hi],
                  "label": J.label(lo, hi), "bootstrap_ci": _bootstrap(x, (ds, tag, q, "boot"))}
    res["D_shuffled_minus_blockpair"] = float(np.mean([tab[s]["delta|shuffled"] - tab[s]["delta|blockpair"]
                                                       for s in valid])) if valid else None
    res["auc_means"] = {k: float(np.mean([tab[s][k] for s in valid])) for k in sorted(AUC_KEYS)} if valid else None
    return res


def sens_valid(row):
    """敏感性纳入：剔除后剩下的应有会话全部在场且全部完成（有 excluded、failed 或 unreadable 都不纳入）。"""
    return 0 < row["n_done"] == len(row["status"])


def describe(tab, subjects):
    """描述性分层（不判定、不出区间标签）：每种 CV 的被试 Δ 人数、均值、标准差。"""
    out = {"n": len(subjects)}
    for q, v in QUESTIONS.items():
        x = [tab[s][f"delta|{v}"] for s in subjects]
        out[q] = {"mean": float(np.mean(x)) if x else None, "sd": float(np.std(x, ddof=1)) if len(x) > 1 else None}
    return out


def per_session_delta(recs, ds, subjects):
    """ds003523 逐会话 Δ（描述）：主分析被试在每个会话阶段的 Δ 均值与标准差。"""
    out = {}
    for ses in SESSIONS[ds]:
        out[ses] = {"n": len(subjects)}
        for q, v in QUESTIONS.items():
            x = [recs[(s, ses)]["auc"][f"delta|{v}"] for s in subjects]
            out[ses][q] = {"mean": float(np.mean(x)) if x else None,
                           "sd": float(np.std(x, ddof=1)) if len(x) > 1 else None}
    return out


def balance_summary(recs, ds, subjects):
    """平衡诊断汇总（3.5，描述）：主分析被试的每个会话先在 20 次重复上取均值，再在会话、被试上取简单均值。"""
    out = {}
    for c in K.CONSTRUCTIONS:
        per_sub = []
        for s in subjects:
            per_sub.append({f: float(np.mean([np.mean([e[f] for e in recs[(s, ses)]["balance"][c]])
                                              for ses in SESSIONS[ds]])) for f in BALANCE_FIELDS})
        out[c] = {f: (float(np.mean([p[f] for p in per_sub])) if per_sub else None) for f in BALANCE_FIELDS}
        # 所属 run：每会话每次重复的入选比例（run 号 → 计数 / 入选总数），先在重复上取均值；
        # 再对拥有该 run 号的会话/被试取简单均值（被试的 run 数不同，各 run 号的分母不同，只描述）
        frac = {}
        for s in subjects:
            for ses in SESSIONS[ds]:
                reps_ = recs[(s, ses)]["balance"][c]
                labels = sorted({x for e in reps_ for x in e["runs"]}, key=int)
                for x in labels:
                    frac.setdefault(x, []).append(float(np.mean([e["runs"].get(x, 0) / sum(e["runs"].values())
                                                                  for e in reps_])))
        out[c]["run_frac"] = {x: {"mean": float(np.mean(v)), "n_sessions": len(v)}
                              for x, v in sorted(frac.items(), key=lambda kv: int(kv[0]))}
    return out


def read_groups(ds):
    with open(HERE / PARTICIPANTS[ds], newline="") as f:
        return {r["participant_id"]: GROUPS.get(r["Group"], r["Group"]) for r in csv.DictReader(f, delimiter="\t")}


def _wcal(wcal, ds):
    w = wcal.get(ds, {})
    if set(w) != AUC_KEYS:
        raise JobError(f"wcal keys incomplete for {ds}")
    for key, e in w.items():
        if not (isinstance(e.get("w"), (int, float)) and np.isfinite(e["w"]) and e["w"] >= 0):
            raise JobError(f"wcal w invalid for {ds} {key}")
    return w


def aggregate(out_root, wcal_path, out_path):
    tsv = Path(out_path).with_name("exclusions.tsv")
    for old in (Path(out_path), tsv):  # 先于任何可能失败的读取：本次失败时不留上一次的汇总
        if old.exists():
            old.unlink()
    check_rounds(out_root)
    lists_all = json.load(open(HERE / "SUBJECT_LISTS.json"))
    wcal_all = json.load(open(wcal_path))["datasets"]
    fp = fingerprint()
    result, excl_rows = {"fingerprint": fp}, []
    for ds in ("ds003523", "ds004117"):
        confirm = list(lists_all[ds]["confirm"])
        dev = sorted(set(lists_all[ds].get("dev", [])) | set(lists_all[ds].get("dev_prerun", [])))
        wcal = _wcal(wcal_all, ds)
        recs, sens_recs = load_sessions(out_root, ds, confirm, fp)
        tab = subject_table(recs, ds, confirm)  # recs 只含名单内规范路径的文件（check_directory 已拦混入）
        sessions_expected = {s: [ses for ses in SESSIONS[ds] if recs[(s, ses)]["status"] != "excluded"]
                             for s in confirm}
        n_exp = sum(len(v) for v in sessions_expected.values())
        n_done = sum(1 for (s, ses), r in recs.items() if r["status"] == "done")
        n_valid = sum(1 for s in confirm if tab[s]["valid"])
        for (s, ses), r in sorted(recs.items()):
            if r["status"] == "excluded":
                excl_rows.append([ds, s, ses, r["reason"], r["n_usable"]["L"], r["n_usable"]["H"], r["k"]])
        failed = [[s, ses, r.get("error")] for (s, ses), r in sorted(recs.items()) if r["status"] == "failed"]
        unreadable = [[s, ses, r["reason_code"], r["channels_tsv_sha256"]] for (s, ses), r in sorted(recs.items())
                      if r["status"] == "unreadable"]
        entry = {
            "n_confirm": len(confirm),
            "gates": {"valid_subjects": [n_valid, len(confirm)], "done_sessions": [n_done, n_exp],
                      "min_frac": J.MIN_FRAC},
            "per_subject": {s: {"status": tab[s]["status"], "valid": tab[s]["valid"], "n_done": tab[s]["n_done"],
                                "n_structure_ok": len(sessions_expected[s])} for s in confirm},
            "failed_sessions": failed,
            "failed_by_session": {ses: sum(1 for f in failed if f[1] == ses) for ses in SESSIONS[ds]},
            "unreadable_sessions": unreadable,  # 计入 done_sessions 分母、记未完成（DEVIATIONS 第 2 条）
            "unreadable_by_session": {ses: sum(1 for u in unreadable if u[1] == ses) for ses in SESSIONS[ds]},
            "excluded_by_session": {ses: sum(1 for (s, x), r in recs.items() if x == ses and r["status"] == "excluded")
                                    for ses in SESSIONS[ds]},
        }
        try:
            J.check_complete(confirm, {s: tab[s] for s in tab}, sessions_expected, dev)
        except ValueError as e:
            entry.update(status="数据不全", reason=str(e))
            result[ds] = entry
            continue
        entry["status"] = "complete"
        entry["main"] = summarize(tab, confirm, ds, "main")
        # 置换诊断（第 6 节）：主分析被试的被试均值 → 数据集均值，落在 0.5 ± w 外 → 需诊断（不改判定）
        entry["perm_diagnosis"] = {
            key: {"perm_mean": (m := float(np.mean([tab[s][f"perm|{key}"] for s in entry["main"]["subjects"]]))),
                  "w": wcal[key]["w"], "needs_diagnosis": bool(abs(m - 0.5) > wcal[key]["w"]),
                  "wcal_m0_flag": wcal[key].get("m0_flag")}
            for key in sorted(AUC_KEYS)}
        main_subj = entry["main"]["subjects"]
        entry["balance_diagnostics"] = balance_summary(recs, ds, main_subj)
        entry["per_session_delta"] = per_session_delta(recs, ds, main_subj)
        if ds in PARTICIPANTS:
            grp = read_groups(ds)
            entry["by_group"] = {g: describe(tab, [s for s in main_subj if grp.get(s) == g]) for g in GROUPS.values()}
            entry["by_group"]["unknown"] = [s for s in main_subj if grp.get(s) not in GROUPS.values()]
        # 描述性：用剩余会话
        desc = {s: dict(tab[s], valid=tab[s]["n_done"] > 0) for s in confirm}
        entry["descriptive_remaining_sessions"] = summarize(desc, confirm, ds, "remaining")
        # 敏感性（描述）：剔除准入普查标记的会话
        if ds in FLAGGED_SESSIONS:
            t2 = subject_table(recs, ds, confirm, drop=frozenset(FLAGGED_SESSIONS[ds]))
            # 剔除标记会话后，剩下的应有会话全部在场且全部完成（excluded、failed 都不算）才纳入（agy 159 第 2 条）
            t2 = {s: dict(t2[s], valid=sens_valid(t2[s])) for s in confirm}
            entry["sensitivity_drop_flagged_sessions"] = summarize(t2, confirm, ds, "dropflag")
        # 敏感性（描述）：剔除标记 run 后重算的会话替换原会话，被试状态按重算记录重新判定
        if ds in FLAGGED_RUNS:
            missing = [[s, r] for (s, r), rec in sorted(sens_recs.items()) if rec is None]
            if missing:
                entry["sensitivity_drop_flagged_runs"] = {"missing": missing}
            else:
                recs3 = dict(recs)
                for (s, _), rec in sens_recs.items():
                    recs3[(s, "ses-01")] = rec
                t3 = subject_table(recs3, ds, confirm)
                entry["sensitivity_drop_flagged_runs"] = summarize(t3, confirm, ds, "droprun")
        result[ds] = entry
    # 先写 TSV，最后写 JSON；JSON 是完成标记并记下 TSV 的哈希，两者对不上即不是同一批
    text = ("dataset\tsubject\tsession\treason\tusable_L\tusable_H\tk\n"
            + "".join("\t".join(str(x) for x in r) + "\n" for r in excl_rows))
    tmp = tsv.with_name(tsv.name + ".tmp")
    tmp.write_text(text)
    tmp.replace(tsv)
    result["exclusions_tsv_sha256"] = hashlib.sha256(text.encode()).hexdigest()
    _dump_atomic(result, out_path)
    return result


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["run"]:
        drop = int(a[a.index("--drop-run") + 1]) if "--drop-run" in a else None
        run_session(a[1], a[2], a[3], a[4], a[5], drop)
    elif a[:1] == ["aggregate"]:
        aggregate(a[1], a[2], a[3])
    else:
        sys.exit(__doc__)
