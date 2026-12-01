"""DEVIATIONS 第 8 条校准：开发被试上冻结 audit.py 与盲复现 smoke 文件的被试级差值（只用开发被试，非确认集）。
用法：python calibrate.py <正式输出目录>   （目录内含 BNCI2014_008-1-main.json、BNCI2014_009-1-main.json）
输出 JSON（12 项原值与差值、d、τ 或校准失败）到 stdout。"""
import hashlib, json, math, sys
from pathlib import Path
REP = Path("<PROJECT_ROOT>/replications/m13-codex")
SMOKE = {"BNCI2014_008": ("smoke-BNCI2014_008-1.json", "bf531ac927d27dfa93bdcbd625b071a34afabe601e75064e5e9126bf56f20f06"),
         "BNCI2014_009": ("smoke-BNCI2014_009-1.json", "4c5259f42c2755236389d1d3a77526f8e505cd4d670b4ef5f0e4d8d0a923c7bc")}
PIPES = ("P1", "P2")

def finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

def formal_subject(obj, pn):
    # aggregate.py 被试级口径：保留会话的臂 AUC 先会话等权平均，Δ = 均值 R − 均值 C。
    kept = [s for s in obj["sessions"].values() if "excluded" not in s]
    vals = {}
    for an in ("R", "C"):
        xs = [s[f"{pn}/{an}"]["auc"] for s in kept]
        if not kept or not all(finite(x) for x in xs):
            return None
        vals[an] = sum(xs) / len(xs)
    vals["delta"] = vals["R"] - vals["C"]
    return vals

def rep_subject(obj, pn):
    sr = obj["subject_results"][pn]
    v = {"R": sr["auc"]["R"], "C": sr["auc"]["C"], "delta": sr["delta"]["R_minus_C"]}
    return v if all(finite(x) for x in v.values()) else None

def main(formal_dir):
    out = {"items": [], "failures": []}
    for ds, (fn, sha) in SMOKE.items():
        p = REP / fn
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got != sha:
            out["failures"].append(f"{fn}: sha256 {got} != {sha}")
            continue
        rep = json.loads(p.read_text())
        fp = Path(formal_dir) / f"{ds}-1-main.json"
        if not fp.exists():
            out["failures"].append(f"missing {fp}")
            continue
        formal = json.loads(fp.read_text())
        out.setdefault("inputs", {})[ds] = {"smoke": fn, "smoke_sha256": got,
                                             "formal": str(fp), "formal_sha256": hashlib.sha256(fp.read_bytes()).hexdigest()}
        for pn in PIPES:
            try:
                f, r = formal_subject(formal, pn), rep_subject(rep, pn)
            except (KeyError, TypeError) as e:
                f = r = None; out["failures"].append(f"{ds}/{pn}: field error {e!r}")
            if f is None or r is None:
                out["failures"].append(f"{ds}/{pn}: missing or nonfinite")
                continue
            for k in ("R", "C", "delta"):
                out["items"].append({"dataset": ds, "pipeline": pn, "field": k,
                                     "formal": f[k], "replication": r[k], "abs_diff": abs(f[k] - r[k])})
    if out["failures"] or len(out["items"]) != 12:
        out.update(status="calibration_failed", d=None, tau=None)
    else:
        d = max(i["abs_diff"] for i in out["items"])
        out.update(status="ok", d=d, tau=(min(0.01, max(0.005, 2 * d)) if d <= 0.01 else None),
                   numeric_comparable=d <= 0.01)
    print(json.dumps(out, indent=1))
    return 0 if out["status"] == "ok" else 1

if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
