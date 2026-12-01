"""M15 偏离第 1 条（DEVIATIONS.md）：冻结 formal.py aggregate 的包装，不改冻结代码。

冻结汇总遇缺会话文件直接 JobError；本脚本只让审定清单 UNFINISHED_DEV1.json 上的 5 个 ds003523 会话
（读 EEG 时确定性报错、没写结果文件）以 status="failed" 记录进入冻结汇总，其余逻辑原样调用 formal.aggregate。

  python aggregate_dev1.py <输出根目录> <wcal_results.json> <结果 json>

完成约定：结果 json 与同名 <结果 json>.dev1_meta.json 配对；meta 里的 result_sha256 与结果文件哈希一致才算
本次成功产物。开始时先删掉结果 json、exclusions.tsv 与 meta，任何前置检查失败都不留旧产物。

校验（任一不过即 JobError）：
  - FROZEN.json 里列出的冻结文件（FROZEN_CHECK）哈希一致；注意 formal 模块在本检查之前已被 import；
  - 清单文件字节哈希等于 PINNED_SHA256，解析出的会话键集合等于 PINNED_KEYS（扩大或删改豁免都被拒）；
  - 清单上的会话结果文件必须不存在；缺失的主会话规范路径必须恰好等于清单；
  - 注入分支核对调用身份与清单键一致、drop_run 为 None；敏感性（drop_run）文件不注入，仍走冻结逻辑。
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import formal as FM  # noqa: E402

UNFINISHED = HERE / "UNFINISHED_DEV1.json"
PINNED_SHA256 = "f6048e6b7f3ff5ab5f1daea5f1af729e504b3c478d3c47ac120fd30ebc6a1de0"
PINNED_KEYS = frozenset({("ds003523", "sub-023", "ses-03"), ("ds003523", "sub-050", "ses-03"),
                         ("ds003523", "sub-072", "ses-03"), ("ds003523", "sub-050", "ses-02"),
                         ("ds003523", "sub-058", "ses-02")})
FROZEN_CHECK = ("formal.py", "constructions.py", "features.py", "prerun.py", "judge.py", "SUBJECT_LISTS.json",
                "admission/cache/ds003523__participants.tsv")


def _sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def check_frozen(frozen_path=HERE / "FROZEN.json"):
    frozen = json.load(open(frozen_path))["sha256"]
    bad = [f for f in FROZEN_CHECK if frozen.get(f) != _sha_bytes((HERE / f).read_bytes())]
    if bad:
        raise FM.JobError(f"frozen files changed or missing from FROZEN.json: {bad}")


def load_unfinished(path=UNFINISHED, pinned_sha=PINNED_SHA256, pinned_keys=PINNED_KEYS):
    """返回 ({键: 条目}, 清单字节哈希)；哈希与键集合都必须等于审定值。"""
    raw = Path(path).read_bytes()
    sha = _sha_bytes(raw)
    if sha != pinned_sha:
        raise FM.JobError(f"unfinished list sha256 {sha} != pinned {pinned_sha}")
    items = json.loads(raw)["sessions"]
    keys = [(it["dataset"], it["subject"], it["session"]) for it in items]
    if len(set(keys)) != len(keys):
        raise FM.JobError("duplicate entries in unfinished list")
    if set(keys) != set(pinned_keys):
        raise FM.JobError(f"unfinished keys differ from pinned set: {sorted(set(keys) ^ set(pinned_keys))}")
    lists = json.load(open(HERE / "SUBJECT_LISTS.json"))
    for ds, sub, ses in keys:
        if ds not in FM.SESSIONS or ses not in FM.SESSIONS[ds] or sub not in lists[ds]["confirm"]:
            raise FM.JobError(f"unfinished entry not in confirm sessions: {(ds, sub, ses)}")
    return {k: it for k, it in zip(keys, items)}, sha


def patch(out_root, unfinished):
    """把冻结汇总里的「缺文件即报错」换成「只允许清单里的会话缺失，并以 failed 记录进入」。返回原函数。"""
    by_path = {FM.session_file(out_root, ds, sub, ses): (ds, sub, ses) for ds, sub, ses in unfinished}
    for p in by_path:
        if p.exists():
            raise FM.JobError(f"listed as unfinished but result file exists: {p}")
    orig_present, orig_load = FM.check_present, FM._load

    def check_present(paths):
        paths = list(paths)
        missing = {p for p in paths if not p.exists()}
        listed_here = {p for p in paths if p in by_path}
        if missing != listed_here:
            raise FM.JobError(f"missing session results: unexpected={sorted(map(str, missing - listed_here))[:10]} "
                              f"listed_but_present={sorted(map(str, listed_here - missing))[:10]}")
        orig_present([p for p in paths if p not in by_path])

    def _load(p, ds, sub, ses, drop_run, fp):
        if p in by_path:
            if by_path[p] != (ds, sub, ses) or drop_run is not None:
                raise FM.JobError(f"injection identity mismatch: path {p} vs {(ds, sub, ses, drop_run)}")
            it = unfinished[by_path[p]]
            return {"dataset": ds, "subject": sub, "session": ses, "drop_run": None, "status": "failed",
                    "error": f"DEV1 {it['error_type']}: {it['error']}"}
        return orig_load(p, ds, sub, ses, drop_run, fp)

    FM.check_present, FM._load = check_present, _load
    return orig_present, orig_load


def meta_path(out_path):
    return Path(str(out_path) + ".dev1_meta.json")


def main(out_root, wcal_path, out_path, unfinished_path=UNFINISHED, **pins):
    out_path = Path(out_path)
    for old in (out_path, out_path.with_name("exclusions.tsv"), meta_path(out_path)):
        if old.exists():
            old.unlink()
    check_frozen()
    unfinished, list_sha = load_unfinished(unfinished_path, **pins)
    saved = patch(Path(out_root), unfinished)
    try:
        FM.aggregate(out_root, wcal_path, out_path)
    finally:
        FM.check_present, FM._load = saved
    meta = {"deviation": "DEVIATIONS.md 第 1 条", "unfinished_sha256": list_sha,
            "injected_failed": [list(k) for k in sorted(unfinished)],
            "result_sha256": _sha_bytes(out_path.read_bytes())}
    FM._dump_atomic(meta, meta_path(out_path))
    return meta


def accept(out_path):
    """消费者只认配对有效的产物。"""
    m = meta_path(out_path)
    return (Path(out_path).exists() and m.exists()
            and json.load(open(m)).get("result_sha256") == _sha_bytes(Path(out_path).read_bytes()))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])
