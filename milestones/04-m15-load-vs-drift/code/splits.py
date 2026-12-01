"""M15 开发集/确认集名单（只读准入普查的元数据，不读任何 EEG 数值）。

规则（登记第 2 节）：
- ds003523：sub-036、sub-037（同一 Original_ID 3013）两者都排除；
  确认集 = 有 3 次会话 EEG 与 events 的其余被试；开发集 = 其余（1–2 次会话）被试。
  工程预跑只用开发集里按种子抽的 4 人。
- ds004117：有 events 的 23 人（编号 001–024，缺 013）中按种子抽 2 人作开发集，其余 21 人为确认集。
"""
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ADM = HERE / "admission"
SEED = 20261110
EXCLUDE_DS003523 = {"sub-036", "sub-037"}



def lists():
    d = json.load(open(ADM / "census_ds003523.json"))
    conf, dev = [], []
    for sub, info in sorted(d["subjects"].items()):
        if sub in EXCLUDE_DS003523:
            continue
        nses = len(info["sessions"])
        if nses == 0:
            continue
        (conf if nses == 3 else dev).append(sub)
    rng = random.Random(SEED)
    dev_prerun = sorted(rng.sample(dev, 4))

    e = json.load(open(ADM / "census_ds004117.json"))
    elig = sorted(s for s, info in e["subjects"].items()
                  if any(r.get("n_trials_listed", 0) for r in info.get("runs", {}).values()))
    rng2 = random.Random(SEED + 1)
    dev2 = sorted(rng2.sample(elig, 2))
    conf2 = [s for s in elig if s not in dev2]
    return {
        "seed": SEED,
        "ds003523": {"confirm": conf, "dev": dev, "dev_prerun": dev_prerun,
                     "excluded": sorted(EXCLUDE_DS003523)},
        "ds004117": {"confirm": conf2, "dev": dev2, "dev_prerun": dev2},
    }


def check(out):
    """登记第 9 节第 2 条的断言：人数、预跑名单、确认集会话齐全、Original_ID 唯一、开发与确认按自然人互斥。"""
    d = json.load(open(ADM / "census_ds003523.json"))
    a, b = out["ds003523"], out["ds004117"]
    assert (len(a["confirm"]), len(a["dev"]), len(b["confirm"]), len(b["dev"])) == (55, 34, 21, 2), "counts"
    assert a["dev_prerun"] == ["sub-018", "sub-044", "sub-059", "sub-081"], a["dev_prerun"]
    assert b["dev_prerun"] == ["sub-009", "sub-016"], b["dev_prerun"]
    for sub in a["confirm"]:
        sess = d["subjects"][sub]["sessions"]
        assert sorted(sess) == ["ses-01", "ses-02", "ses-03"], (sub, sorted(sess))
        for ses, info in sess.items():
            assert any(f.endswith("_eeg.set") for f in info["eeg_files"]) and info.get("seq"), (sub, ses)
    ids = {}
    for sub, info in d["subjects"].items():
        ids.setdefault(info["Original_ID"], []).append(sub)
    dup = {k: v for k, v in ids.items() if len(v) > 1}
    assert all(set(v) <= set(a["excluded"]) for v in dup.values()), dup
    used = a["confirm"] + a["dev"]
    oid = [d["subjects"][s]["Original_ID"] for s in used]
    assert len(oid) == len(set(oid)), "Original_ID not unique among used subjects"
    assert not set(a["confirm"]) & set(a["dev"]) and not set(b["confirm"]) & set(b["dev"]), "overlap"
    return True


if __name__ == "__main__":
    out = lists()
    check(out)
    for k in ("ds003523", "ds004117"):
        print(k, {kk: (len(v) if isinstance(v, list) else v) for kk, v in out[k].items()})
    json.dump(out, open(HERE / "SUBJECT_LISTS.json", "w"), indent=1)
