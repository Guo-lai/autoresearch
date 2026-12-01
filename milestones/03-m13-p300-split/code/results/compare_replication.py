"""DEVIATIONS 8 screening of the independent replication against formal results.
Calibration d=0.0144>0.01 -> tau unavailable: pass/fail on structure only (session set + ok/excluded per session);
numeric diffs (P1/P2 subject-level AUC(R), AUC(C), Delta; session-equal) are reported, never used for pass/fail.
Container Codex review m13-rep-compare-20261111: explicit roster, strict field/structure parsing, comparability separate from structure."""
import json, math
from pathlib import Path
M = Path("<PROJECT_ROOT>/m13-p300-split")
REP = Path("<PROJECT_ROOT>/replications/m13-codex/INDEPENDENT")
agg = json.load(open(M / "results/aggregate.json"))
CONFIRM = {"BNCI2014_008": range(2, 9), "BNCI2014_009": range(2, 11), "BI2013a": range(2, 25),
           "BNCI2015_003": range(2, 11), "Huebner2017": range(2, 14), "Lee2019_ERP": range(2, 55)}
COMPARABILITY = {("Huebner2017", 11): "改后配置、可比性未核实（第 11 条）",
                 ("Lee2019_ERP", 41): "改后配置、核为可比（第 11 条）", ("Lee2019_ERP", 54): "改后配置、核为可比（第 11 条）"}
LEE_SAMPLE = [2, 5, 10, 13, 20, 25, 29, 33, 41, 54]
REP_MISSING_DECLARED = {("Huebner2017", s) for s in (2, 3, 4, 5, 6, 8)}   # DEV10
fin = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)

def structure(items, key_status):
    """items: list of (session_id, status). Returns (dict, error)."""
    ids = [i for i, _ in items]
    if len(ids) != len(set(ids)):
        return None, f"duplicate session ids {ids}"
    bad = [st for _, st in items if st not in ("ok", "excluded")]
    if bad:
        return None, f"unexpected status {bad}"
    return dict(items), None

rows = []
missing_formal = {(m["dataset"], m["subject"]) for m in agg["missing"]}
for ds, subs in CONFIRM.items():
    for s in subs:
        row = {"dataset": ds, "subject": s, "comparability": COMPARABILITY.get((ds, s), "原配置"), "errors": []}
        fp, rp = M / "formal" / ds / f"{s}-main.json", REP / ds / f"{s}.json"
        if (ds, s) in missing_formal or not fp.exists():
            row.update(formal="正式缺失、不比", compared=False, structure_pass=None); rows.append(row); continue
        fm = json.load(open(fp))
        fstruct, e = structure([(k, "excluded" if "excluded" in v else "ok") for k, v in fm["sessions"].items()], "formal")
        if e: row["errors"].append("formal: " + e)
        if not rp.exists():
            row.update(formal="正式有效", compared=False, structure_pass=False,
                       rep="复现缺失" + ("（第 10 条声明）" if (ds, s) in REP_MISSING_DECLARED else "（未声明！）" if not (ds == "Lee2019_ERP" and s not in LEE_SAMPLE) else "（未抽样）"))
            rows.append(row); continue
        r = json.load(open(rp))
        if r.get("dataset") != ds or r.get("subject") != s:
            row["errors"].append("replication identity mismatch")
        rstruct, e = structure([(x.get("session"), x.get("status")) for x in r.get("sessions", [])], "rep")
        if e: row["errors"].append("rep: " + e)
        same = fstruct is not None and rstruct is not None and fstruct == rstruct
        all_excl = fstruct is not None and all(v == "excluded" for v in fstruct.values())
        diffs = {}
        if not all_excl:
            fs = agg["subjects"].get(ds, {}).get(str(s), {})
            for p in ("P1", "P2"):
                try:
                    sr = r["subject_results"][p]
                    pairs = {"R": (fs[p]["arms"]["R"], sr["auc"]["R"]), "C": (fs[p]["arms"]["C"], sr["auc"]["C"]),
                             "delta": (fs[p]["delta"], sr["delta"]["R_minus_C"])}
                except (KeyError, TypeError) as exc:
                    row["errors"].append(f"{p}: missing field {exc!r}"); continue
                for k, (a, b) in pairs.items():
                    if not (fin(a) and fin(b)):
                        row["errors"].append(f"{p}/{k}: nonfinite"); continue
                    diffs[f"{p}/{k}"] = {"formal": a, "rep": b, "abs_diff": abs(a - b)}
            if len(diffs) != 6:
                row["errors"].append(f"only {len(diffs)}/6 numeric values")
        row.update(formal="正式有效" + ("（全部会话排除，无数值）" if all_excl else ""), rep="已比对", compared=True,
                   structure_equal=same, structure_pass=same and not row["errors"], numeric=diffs,
                   max_abs_diff=max((v["abs_diff"] for v in diffs.values()), default=None))
        rows.append(row)
lee = {x["subject"]: x for x in rows if x["dataset"] == "Lee2019_ERP" and x["subject"] in LEE_SAMPLE}
trigger = [s for s, x in lee.items() if x["formal"].startswith("正式有效") and x["structure_pass"] is not True]
assert len(lee) == 10
out = {"rule": "DEVIATIONS 8; tau unavailable (d=0.014420816326530805) -> structure-only screening; numeric diffs report-only",
       "lee_sample": {str(s): {"formal": x["formal"], "structure_pass": x["structure_pass"], "comparability": x["comparability"]} for s, x in lee.items()},
       "lee_expansion_triggered": bool(trigger), "lee_trigger_subjects": trigger, "rows": rows}
json.dump(out, open(M / "results/replication_compare.json", "w"), ensure_ascii=False, indent=1)
for x in rows:
    if x["compared"] or x["dataset"] == "Huebner2017" or x["subject"] in LEE_SAMPLE and x["dataset"] == "Lee2019_ERP":
        print(x["dataset"], x["subject"], x["formal"], x.get("rep"), x["comparability"], "structure_pass=", x["structure_pass"],
              "" if x.get("max_abs_diff") is None else f"maxdiff={x['max_abs_diff']:.4f}", x["errors"] or "")
print("compared:", sum(x["compared"] for x in rows), "structure_pass:", sum(x["structure_pass"] is True for x in rows),
      "errors:", sum(bool(x["errors"]) for x in rows))
print("Lee expansion triggered:", out["lee_expansion_triggered"], trigger)
