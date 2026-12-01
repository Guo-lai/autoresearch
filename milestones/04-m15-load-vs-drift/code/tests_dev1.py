"""aggregate_dev1.py 的测试（偏离第 1 条）：合成世界里删掉清单上的 5 个会话文件，经包装汇总。

python tests_dev1.py                    正常模式，全部 expect 应通过
python tests_dev1.py --mutate present   缺失核对置空：应恰好 dev1-unlisted-missing-rejected 失败
python tests_dev1.py --mutate keys      键集合核对置空：应恰好 dev1-sixth-entry-rejected 失败
"""
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import aggregate_dev1 as A  # noqa: E402
import constructions as K  # noqa: E402
import formal as FM  # noqa: E402

MUTATE = sys.argv[sys.argv.index("--mutate") + 1] if "--mutate" in sys.argv else None
fails = []


def expect(name, ok):
    print(("PASS " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


L = json.load(open(HERE / "SUBJECT_LISTS.json"))
FP = FM.fingerprint()
KEYS = sorted(FM.AUC_KEYS)
UNF, _ = A.load_unfinished()
ORIG = (FM.check_present, FM._load)

if MUTATE == "present":
    _p = A.patch

    def _patch_mut(out_root, unfinished):
        saved = _p(out_root, unfinished)
        FM.check_present = lambda paths: None
        return saved
    A.patch = _patch_mut
elif MUTATE == "keys":
    _lu = A.load_unfinished

    def _lu_mut(path=A.UNFINISHED, pinned_sha=A.PINNED_SHA256, pinned_keys=None):
        items = json.loads(Path(path).read_bytes())["sessions"]
        return _lu(path, pinned_sha, {(i["dataset"], i["subject"], i["session"]) for i in items})
    A.load_unfinished = _lu_mut


def rec(ds, sub, ses, d=0.02, drop_run=None):  # 与 tests_prerun._rec 的 done 分支相同
    r = {"dataset": ds, "subject": sub, "session": ses, "drop_run": drop_run, "status": "done",
         "fingerprint": FP, "R_REPS": K.R_REPS, "N_PERM": K.N_PERM, "n_trials": 150,
         "k": 12, "n_usable": {"L": 48, "H": 48}, "per_segment_LH": [[12, 12]] * 4}
    auc = {k: 0.6 for k in KEYS}
    for v in K.CVS:
        auc[f"B|{v}"] = 0.6 + d
        auc[f"delta|{v}"] = auc[f"B|{v}"] - auc[f"C|{v}"]
    bal = {f: 0.5 for f in FM.BALANCE_FIELDS}
    bal.update(prev_L=0.3, prev_H=0.3, prev_O=0.3, prev_none=0.1, run_edge=10.0, idx=70.0, runs={"1": 48})
    r.update(auc=auc, perm={k: 0.5 for k in KEYS},
             balance={c: [dict(bal) for _ in range(K.R_REPS)] for c in K.CONSTRUCTIONS})
    return r


def world(drop=tuple(UNF), edit=None):
    root = Path(tempfile.mkdtemp())
    for ds in FM.SESSIONS:
        (root / ds).mkdir()
        for i, sub in enumerate(L[ds]["confirm"]):
            for j, ses in enumerate(FM.SESSIONS[ds]):
                if (ds, sub, ses) not in drop:
                    json.dump(rec(ds, sub, ses, d=0.01 * (i % 5) + 0.001 * j),
                              open(FM.session_file(root, ds, sub, ses), "w"))
    for sub, run in FM.FLAGGED_RUNS["ds004117"]:
        json.dump(rec("ds004117", sub, "ses-01", drop_run=run),
                  open(FM.session_file(root, "ds004117", sub, "ses-01", run), "w"))
    json.dump({"datasets": {ds: {k: {"w": 0.02, "m0_flag": False} for k in KEYS} for ds in FM.SESSIONS}},
              open(root / "wcal.json", "w"))
    shutil.copy(A.UNFINISHED, root / "unf.json")
    if edit:
        edit(root)
    return root


def call(root, **pins):
    return A.main(root, root / "wcal.json", root / "out.json", root / "unf.json", **pins)


def run(drop=tuple(UNF), edit=None, **pins):
    root = world(drop, edit)
    try:
        call(root, **pins)
        return (json.load(open(root / "out.json")), json.load(open(A.meta_path(root / "out.json"))),
                A.accept(root / "out.json")), None
    except Exception as e:  # noqa: BLE001
        return None, f"{type(e).__name__}: {e}"
    finally:
        shutil.rmtree(root)


def restored():
    return (FM.check_present, FM._load) == ORIG


def edit_json(path_fn, fn):
    def _e(root):
        p = path_fn(root)
        r = json.load(open(p))
        fn(r)
        json.dump(r, open(p, "w"))
    return _e


def append_entry(root, entry, dup=False):
    p = root / "unf.json"
    d = json.load(open(p))
    d["sessions"].append(d["sessions"][0] if dup else entry)
    p.write_text(json.dumps(d))
    return hashlib.sha256(p.read_bytes()).hexdigest()


OFF = ("ds003523", L["ds003523"]["confirm"][0], "ses-01")
off_path = lambda root: FM.session_file(root, *OFF)  # noqa: E731

# 1. 正例：清单 5 会话缺失 → 汇总成功，failed 进分母，产物配对有效
r, e = run()
if r:
    out, meta, ok = r
    d3 = out["ds003523"]
    lost = {s for _, s, _ in UNF}
    conf = L["ds003523"]["confirm"]
    x = [0.01 * (i % 5) + 0.001 for i, s in enumerate(conf) if s not in lost]
    expect("dev1-ok", d3["status"] == "complete"
           and d3["gates"]["done_sessions"] == [3 * len(conf) - 5, 3 * len(conf)]
           and d3["gates"]["valid_subjects"] == [len(conf) - len(lost), len(conf)]
           and sorted((f[0], f[1]) for f in d3["failed_sessions"]) == sorted((s, ses) for _, s, ses in UNF)
           and all(f[2].startswith("DEV1 ") for f in d3["failed_sessions"])
           and d3["main"]["n"] == len(conf) - len(lost)
           and abs(d3["main"]["Q1"]["mean"] - float(np.mean(x))) < 1e-9
           and all(not d3["per_subject"][s]["valid"] for s in lost)
           and d3["per_subject"]["sub-050"]["n_done"] == 1
           and out["ds004117"]["gates"]["done_sessions"] == [21, 21]
           and len(meta["injected_failed"]) == 5 and meta["unfinished_sha256"] == A.PINNED_SHA256 and ok)
else:
    expect(f"dev1-ok {e}", False)
expect("dev1-restored-after-ok", restored())

# 2. 清单外再缺一个主会话文件 → 作业错误
_, e = run(drop=tuple(UNF) + (OFF,))
expect("dev1-unlisted-missing-rejected", e is not None and "missing session results" in e)

# 3. 清单上的会话其实有文件 → 清单过期
first = sorted(UNF)[0]
_, e = run(drop=tuple(k for k in UNF if k != first))
expect("dev1-listed-but-present-rejected", e is not None and "result file exists" in e)

# 4. 清单被删改（追加一条）→ 哈希不符
_, e = run(edit=lambda root: append_entry(root, {"dataset": "ds003523", "subject": "sub-999", "session": "ses-01",
                                                 "error_type": "X", "error": "x"}))
expect("dev1-tampered-list-rejected", e is not None and "!= pinned" in e)

# 5. 合法名单内第六项（哈希按新文件放行）→ 键集合不符
root = world(drop=tuple(UNF) + (OFF,))
sha6 = append_entry(root, {"dataset": OFF[0], "subject": OFF[1], "session": OFF[2], "error_type": "X", "error": "x"})
try:
    call(root, pinned_sha=sha6, pinned_keys=A.PINNED_KEYS)
    e = None
except Exception as ex:  # noqa: BLE001
    e = f"{type(ex).__name__}: {ex}"
shutil.rmtree(root)
expect("dev1-sixth-entry-rejected", e is not None and "differ from pinned" in e)

# 6. 重复条目（哈希按新文件放行）→ 拒绝
root = world()
shad = append_entry(root, None, dup=True)
try:
    call(root, pinned_sha=shad, pinned_keys=A.PINNED_KEYS)
    e = None
except Exception as ex:  # noqa: BLE001
    e = f"{type(ex).__name__}: {ex}"
shutil.rmtree(root)
expect("dev1-duplicate-entry-rejected", e is not None and "duplicate" in e)

# 7–9. 清单外现有结果坏了，冻结校验照常拦
_, e = run(edit=edit_json(off_path, lambda r: r.update(subject="sub-xxx")))
expect("dev1-offlist-identity-rejected", e is not None and "record identity" in e)
_, e = run(edit=edit_json(off_path, lambda r: r.update(fingerprint="bad")))
expect("dev1-offlist-fingerprint-rejected", e is not None and "fingerprint" in e)
_, e = run(edit=edit_json(off_path, lambda r: r["auc"].update({KEYS[0]: float("nan")})))
expect("dev1-offlist-nonfinite-rejected", e is not None and "non-finite" in e)
_, e = run(edit=edit_json(off_path, lambda r: r.update(k=4)))
expect("dev1-offlist-structure-rejected", e is not None and e.startswith("JobError") and ("recomputed" in e or "balance run counts" in e))  # k 被改：冻结的平衡校验先于结构校验拦下

# 10. 敏感性 drop_run 文件缺失 → 按冻结逻辑报 missing，不注入
sub_r, run_r = sorted(FM.FLAGGED_RUNS["ds004117"])[0]
r, e = run(edit=lambda root: FM.session_file(root, "ds004117", sub_r, "ses-01", run_r).unlink())
expect("dev1-droprun-missing-reported", e is None and r[0]["ds004117"]["sensitivity_drop_flagged_runs"]
       == {"missing": [[sub_r, run_r]]} and r[0]["ds004117"]["failed_sessions"] == [])
# 11. 敏感性文件存在但损坏 → 拒绝
_, e = run(edit=edit_json(lambda root: FM.session_file(root, "ds004117", sub_r, "ses-01", run_r),
                          lambda r: r.update(drop_run=99)))
expect("dev1-droprun-corrupt-rejected", e is not None and "record identity" in e)

# 12. 冻结汇总中途抛异常（校准文件损坏）→ 补丁恢复、旧产物不留
root = world()
call(root)
(root / "wcal.json").write_text("{broken")
try:
    call(root)
    e = None
except Exception as ex:  # noqa: BLE001
    e = str(ex)
expect("dev1-midway-error-cleans-and-restores", e is not None and restored()
       and not (root / "out.json").exists() and not (root / "exclusions.tsv").exists()
       and not A.meta_path(root / "out.json").exists() and not A.accept(root / "out.json"))
shutil.rmtree(root)

# 13. 前置检查失败（清单被改）→ 旧结果、exclusions.tsv、meta 都已删
root = world()
call(root)
append_entry(root, None, dup=True)
try:
    call(root)
    e = None
except Exception as ex:  # noqa: BLE001
    e = str(ex)
expect("dev1-precheck-fail-clears-old", e is not None and not (root / "out.json").exists()
       and not (root / "exclusions.tsv").exists() and not A.meta_path(root / "out.json").exists())
shutil.rmtree(root)

# 14. 结果与 meta 不配对 → accept 拒绝
root = world()
call(root)
with open(root / "out.json", "a") as fh:
    fh.write(" ")
expect("dev1-accept-detects-mismatch", not A.accept(root / "out.json"))
shutil.rmtree(root)

# 15. 冻结文件哈希：通过分支与拒绝分支
try:
    A.check_frozen()
    expect("dev1-frozen-hash-ok", True)
except Exception as ex:  # noqa: BLE001
    expect(f"dev1-frozen-hash-ok {ex}", False)
tmp = Path(tempfile.mkdtemp()) / "FROZEN.json"
fz = json.load(open(HERE / "FROZEN.json"))
fz["sha256"]["formal.py"] = "0" * 64
tmp.write_text(json.dumps(fz))
try:
    A.check_frozen(tmp)
    e = None
except Exception as ex:  # noqa: BLE001
    e = str(ex)
expect("dev1-frozen-hash-mismatch-rejected", e is not None and "formal.py" in e)
shutil.rmtree(tmp.parent)

print("FAILED:", fails if fails else "none")
if MUTATE:
    want = {"present": ["dev1-unlisted-missing-rejected"], "keys": ["dev1-sixth-entry-rejected"]}[MUTATE]
    ok = fails == want
    print(f"mutate {MUTATE}: expected exactly {want} to fail ->", "OK" if ok else "UNEXPECTED")
    sys.exit(0 if ok else 1)
sys.exit(1 if fails else 0)
