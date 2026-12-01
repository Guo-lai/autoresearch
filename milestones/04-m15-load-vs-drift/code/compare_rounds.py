"""M15 DEVIATIONS 第 2 条：首轮（formal/，v1.9）与 v1.10 重跑（formal_v110/）逐会话一致性核对，汇总的前置条件。

核对内容（全部通过才在重跑根写 ROUNDS_OK.json，formal.py aggregate 只认它）：
  1. 首轮文件集合与 FIRST_ROUND_v19.sha256 完全相同、逐文件哈希相同，且等于「应有清单 − 首轮缺的 5 例」；
  2. 重跑文件集合恰为应有清单（ds003523 确认集 × 3 会话；ds004117 确认集主会话 + 标记 run 的 drop-run 会话）；
  3. 每条重跑记录过 formal 的身份、指纹、取值、平衡、结构校验；每条首轮记录过身份、取值、平衡、结构校验，
     且首轮指纹全部相同（v1.9 指纹不再可算，只要求一致）；
  4. 5 例新增的状态：3 例 unreadable、sub-050/ses-02 done、sub-058/ses-02 excluded；
  5. 两轮共同的会话去掉 fingerprint 后逐字段比较：结构、身份、状态、整数、布尔、字符串一律精确相等；
     只有 auc / perm / balance 下两边都是有限浮点数的叶子允许绝对差 ≤ 1e-9（事先写定，不因看到差异放宽）。
只输出计数、会话身份、首个不一致字段的路径与校验报错原文（formal 的报错不含分数），不输出任何分数值。
用法：python compare_rounds.py <首轮根> <重跑根>   rc 0 = 一致并写凭据；1 = 不一致（停止汇总、先查原因）
"""
import datetime
import hashlib
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import formal as FM  # noqa: E402

TOL = 1e-9
TOL_KEYS = ("auc", "perm", "balance")
FIRST_MANIFEST = HERE / "FIRST_ROUND_v19.sha256"
NEW_STATUS = {"ds003523/sub-023_ses-03.json": "unreadable", "ds003523/sub-050_ses-03.json": "unreadable",
              "ds003523/sub-072_ses-03.json": "unreadable", "ds003523/sub-050_ses-02.json": "done",
              "ds003523/sub-058_ses-02.json": "excluded"}


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def roster():
    """应有清单：相对路径 → (数据集, 被试, 会话, drop_run)。"""
    lists = json.load(open(HERE / "SUBJECT_LISTS.json"))
    out = {}
    for ds in FM.SESSIONS:
        confirm = lists[ds]["confirm"]
        keys = [(s, ses, None) for s in confirm for ses in FM.SESSIONS[ds]]
        keys += [(s, "ses-01", run) for s, run in FM.FLAGGED_RUNS.get(ds, ()) if s in confirm]
        for s, ses, run in keys:
            p = FM.session_file(Path("."), ds, s, ses, run)
            out[f"{ds}/{p.name}"] = (ds, s, ses, run)
    return out


def _present(root):
    return {f"{ds}/{p.name}" for ds in FM.SESSIONS for p in (Path(root) / ds).glob("*")}


def _isfloat(x):
    return isinstance(x, float)


def first_diff(a, b, path="", tol_ok=False):
    """首个不一致字段的路径（不含取值）；一致返回 None。tol_ok 只在 TOL_KEYS 子树内为真。"""
    if _isfloat(a) or _isfloat(b):
        if not (_isfloat(a) and _isfloat(b)):
            return path or "<root>"
        if not (math.isfinite(a) and math.isfinite(b)):
            return f"{path}<nonfinite>"
        if tol_ok:
            return None if abs(a - b) <= TOL else path
        return None if a == b else path
    if type(a) is not type(b):
        return path or "<root>"
    if isinstance(a, dict):
        if set(a) != set(b):
            return f"{path}{{keys}}"
        for k in sorted(a):
            d = first_diff(a[k], b[k], f"{path}.{k}" if path else str(k), tol_ok or (not path and k in TOL_KEYS))
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}[len]"
        for i, (x, y) in enumerate(zip(a, b)):
            d = first_diff(x, y, f"{path}[{i}]", tol_ok)
            if d:
                return d
        return None
    return None if a == b else path or "<root>"


def _check(rec, key, fp):
    ds, s, ses, run = key
    FM.check_identity(rec, ds, s, ses, run)
    if fp is not None:
        FM.check_fingerprint(rec, fp)
    FM.check_values(rec)
    FM.check_structure(rec)


def compare(first, rerun, manifest=FIRST_MANIFEST):
    R = roster()
    errors, diffs = [], []
    man = {}
    for line in Path(manifest).read_text().splitlines():
        h, rel = line.split("  ", 1)
        man[rel] = h
    pf, pr = _present(first), _present(rerun)
    exp_first = set(R) - set(NEW_STATUS)
    if set(man) != exp_first:
        errors.append(["first-manifest-roster", sorted(set(man) ^ exp_first)[:10]])
    if pf != set(man):
        errors.append(["first-files-vs-manifest", sorted(pf ^ set(man))[:10]])
    if pr != set(R):
        errors.append(["rerun-files-vs-roster", sorted(pr ^ set(R))[:10]])
    for rel in sorted(pf & set(man)):
        if _sha(Path(first) / rel) != man[rel]:
            errors.append(["first-hash", rel])
    recs = {}
    fp_now = FM.fingerprint()
    first_fps = set()
    for tag, root, keys, fp in (("first", first, sorted(pf & set(R)), None), ("rerun", rerun, sorted(pr & set(R)), fp_now)):
        for rel in keys:
            try:
                r = json.load(open(Path(root) / rel))
                _check(r, R[rel], fp)
                recs[(tag, rel)] = r
                if tag == "first":
                    first_fps.add(r.get("fingerprint"))
            except Exception as e:
                errors.append([f"{tag}-record", rel, f"{type(e).__name__}: {e}"])
    if len(first_fps) > 1:
        errors.append(["first-fingerprints-differ", len(first_fps)])
    for rel, st in NEW_STATUS.items():
        r = recs.get(("rerun", rel))
        if r is None or r.get("status") != st:
            errors.append(["new-session-status", rel, st, None if r is None else r.get("status")])
    common = sorted(rel for (tag, rel) in recs if tag == "first" and ("rerun", rel) in recs)
    for rel in common:
        a, b = dict(recs[("first", rel)]), dict(recs[("rerun", rel)])
        a.pop("fingerprint", None)
        b.pop("fingerprint", None)
        d = first_diff(a, b)
        if d:
            diffs.append([rel, d])
    per_ds = {ds: {"first": sum(1 for r in pf if r.startswith(ds + "/")),
                   "rerun": sum(1 for r in pr if r.startswith(ds + "/")),
                   "common_compared": sum(1 for r in common if r.startswith(ds + "/"))} for ds in FM.SESSIONS}
    rep = {"roster": len(R), "per_dataset": per_ds, "n_common_compared": len(common), "n_differing": len(diffs),
           "differing": diffs, "errors": errors}
    rep["ok"] = bool(not errors and not diffs and len(common) == len(exp_first))
    return rep


def certificate(rerun, manifest=FIRST_MANIFEST):
    return {"ok": True, "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "compare_rounds_sha256": _sha(HERE / "compare_rounds.py"), "first_manifest_sha256": _sha(manifest),
            "rerun_files": {f"{ds}/{q.name}": _sha(q) for ds in FM.SESSIONS for q in sorted((Path(rerun) / ds).glob("*"))}}


def main(first, rerun):
    cert = Path(rerun) / FM.ROUNDS_CERT
    if cert.exists():
        cert.unlink()  # 先清旧凭据：本次不一致时不留上一次的通过
    rep = compare(first, rerun)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    if rep["ok"]:
        tmp = cert.with_name(cert.name + ".tmp")
        tmp.write_text(json.dumps(certificate(rerun), indent=1))
        tmp.replace(cert)
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
