"""M13 preregistration v2 aggregation. Never imports MOABB/audit or reads EEG.
Exit 0: reported (possibly insufficient); 2: job error, no judgment; 3: control gate.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re

import stats as S

# Local MOABB source, runner/venvs/moabb/lib/python3.12/site-packages/moabb/datasets/
# bnci/bnci_2014.py:1165,1362; braininvaders.py:882;
# bnci/bnci_2015.py:834; huebner_llp.py:58,390; Lee2019.py:100.
# Copy subject lists, NEVER instantiate datasets (constructors may access network).
SUBJECT_LISTS = {
    "BNCI2014_008": tuple(range(1, 9)),
    "BNCI2014_009": tuple(range(1, 11)),
    "BI2013a": tuple(range(1, 25)),
    "BNCI2015_003": tuple(range(1, 11)),
    "Huebner2017": tuple(range(1, 14)),
    "Lee2019_ERP": tuple(range(1, 55)),
}
VERSIONS = {"mne": "1.13.2", "moabb": "1.7.2", "sklearn": "1.9.1", "pyriemann": "0.12"}
PIPELINES = ("P1", "P2")


def difference(r, c):
    return r - c


def is_declared_missing(manifest, ds, subject):
    return str(subject) in manifest.get(ds, {})


def unlisted_missing(manifest, ds, subject):
    return not is_declared_missing(manifest, ds, subject)


def is_development(ds, subject):
    return subject == SUBJECT_LISTS[ds][0]


def valid_versions(obj):
    return obj.get("versions") == VERSIONS


def valid_seeds(obj):
    return obj.get("seeds") == [0, 1, 2, 3, 4]


def secondary_eligible(n):
    # Section 3 threshold reused per secondary analysis: < 5 subjects with a value -> dataset left out.
    return n >= 5


def valid_mode(obj, kind):
    return obj.get("engineering") is False and obj.get("null") is (kind == "null")


def valid_auc(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def bad_flags(row):
    return bool(row.get("flags_any_nonfinite") or row.get("flags_any_constant_scores"))


def eligible_dataset(n):
    return n >= 5


def enough_datasets(n):
    return n >= 3


def strictly_exceeds(value, limit):
    # Averaging/subtraction can move an exact boundary by a few machine ulps.
    # This only absorbs roundoff (8 ulps at AUC scale), not a scientific tolerance.
    return value > limit and not math.isclose(
        value, limit, rel_tol=0.0, abs_tol=8 * math.ulp(1.0))


def delta_anomaly(value):
    return strictly_exceeds(abs(value), 0.01)


def auc_anomaly(value):
    return strictly_exceeds(abs(value - 0.5), 0.02)


def dataset_delta_anomaly(value):
    # §7 v4：单数据集负对照门，阈值比合并门宽（单数据集点估计噪声更大）
    return strictly_exceeds(abs(value), 0.02)


def dataset_auc_anomaly(value):
    return strictly_exceeds(abs(value - 0.5), 0.03)


def stop_at_gate(anomaly, override):
    return anomaly and not override


def secondary_pair(r, c):
    return r is not None and c is not None


def all_excluded(sessions):
    return not any("excluded" not in sess for sess in sessions.values())


def valid_draws(sess):
    return {k for k in sess if k.startswith("null")} == {f"null{i}" for i in range(5)}


def matching_sessions(main, null):
    return set(main) == set(null) and all(
        ("excluded" in main[k]) == ("excluded" in null[k]) for k in main)


def mean(values):
    return sum(values) / len(values) if values else None


def validate_arm(row, label, errors, required=True):
    if not isinstance(row, dict):
        errors.append(f"{label}: missing arm object")
        return
    if bad_flags(row):
        errors.append(f"{label}: nonfinite/constant score flag")
    value = row.get("auc")
    if required and not valid_auc(value):
        errors.append(f"{label}: missing or nonfinite auc")
    elif value is not None and not valid_auc(value):
        errors.append(f"{label}: nonfinite auc")
    wc = row.get("auc_within_char")
    if wc is not None and not valid_auc(wc):
        errors.append(f"{label}: nonfinite auc_within_char")
    if required and row.get("n_skipped_small_train", 0):
        errors.append(f"{label}: skipped fold in required arm")


def validate_result(obj, ds, subject, kind, errors, label):
    if obj.get("dataset") != ds or obj.get("subject") != subject:
        errors.append(f"{label}: filename/content identity mismatch")
    if not valid_versions(obj):
        errors.append(f"{label}: versions differ from preregistration section 5")
    if not valid_mode(obj, kind):
        errors.append(f"{label}: engineering/null mode mismatch")
    if not valid_seeds(obj):
        errors.append(f"{label}: seeds differ from preregistration (smoke-test output?)")
    sessions = obj.get("sessions")
    if not isinstance(sessions, dict) or not sessions:
        errors.append(f"{label}: sessions must be a nonempty object")
        return
    for sn, sess in sessions.items():
        loc = f"{label}/{sn}"
        if not isinstance(sess, dict):
            errors.append(f"{loc}: invalid session")
            continue
        if "excluded" in sess:
            continue
        if kind == "null":
            if not valid_draws(sess):
                errors.append(f"{loc}: expected null0..null4 exactly")
            for draw in range(5):
                if f"null{draw}" not in sess:
                    continue  # completeness is checked by valid_draws above
                for pn in PIPELINES:
                    for an in ("R", "C"):
                        validate_arm(sess.get(f"null{draw}", {}).get(f"{pn}/{an}"),
                                     f"{loc}/null{draw}/{pn}/{an}", errors)
        else:
            for pn in PIPELINES:
                for an in ("R", "C", "RG", "Rm") + (("R3", "C3") if ds == "BNCI2014_009" else ()):
                    validate_arm(sess.get(f"{pn}/{an}"), f"{loc}/{pn}/{an}", errors,
                                 required=an not in ("RG", "Rm"))


def summarize(values, classify=False):
    """Only stats.py implements weighting, bootstrap, intervals, and judgments."""
    if not values:
        return {"mean": None, "ci": None, "n": {}, **({"class": "insufficient"} if classify else {})}
    result = {"mean": S.pooled_mean(values), "n": {ds: len(v) for ds, v in values.items()}}
    if any(len(v) < 2 for v in values.values()):
        result["ci"] = None
        if classify:
            result["class"] = "insufficient"
        return result
    bounds = S.ci(S.boot(values))
    result["ci"] = bounds
    if classify:
        result["class"] = S.classify(*bounds)
    return result


def aggregate(directory, missing_path=None, report_despite_anomaly=False):
    directory = Path(directory)
    out = {"control_anomaly": False, "report_despite_anomaly": report_despite_anomaly,
           "status": "validating", "input_sha256": [], "missing": [],
           "excluded_subjects": [], "excluded_sessions": [], "excluded_runs": []}
    errors, loaded = [], {}
    manifest = {}
    if missing_path:
        raw = Path(missing_path).read_bytes()
        out["missing_manifest"] = {"path": str(Path(missing_path).resolve()),
                                   "sha256": hashlib.sha256(raw).hexdigest()}
        manifest = json.loads(raw)
        if not isinstance(manifest, dict):
            raise ValueError("missing manifest must be an object")
        for ds, subjects in manifest.items():
            if ds not in SUBJECT_LISTS or not isinstance(subjects, dict):
                raise ValueError(f"invalid missing manifest dataset: {ds}")
            for subject, reason in subjects.items():
                if subject not in {str(s) for s in SUBJECT_LISTS[ds][1:]} or not isinstance(reason, str) or not reason.strip():
                    raise ValueError(f"invalid missing manifest subject/reason: {ds}/{subject}")
    if not directory.is_dir():
        errors.append(f"not a result directory: {directory}")
    pattern = re.compile(r"(.+)-s([0-9]+)-(main|null)\.json$")
    for path in sorted(directory.glob("*.json")):
        match = pattern.fullmatch(path.name)
        if not match:
            errors.append(f"{path.name}: unexpected result filename")
            continue
        ds, subject, kind = match.group(1), int(match.group(2)), match.group(3)
        raw = path.read_bytes()
        out["input_sha256"].append({"path": str(path.resolve()), "sha256": hashlib.sha256(raw).hexdigest()})
        if ds not in SUBJECT_LISTS or subject not in SUBJECT_LISTS[ds]:
            errors.append(f"{path.name}: unexpected dataset/subject")
            continue
        if is_development(ds, subject):
            errors.append(f"{path.name}: development subject in confirmation input")
            continue
        key = (ds, subject, kind)
        if key in loaded:
            errors.append(f"{path.name}: duplicate subject/type")
            continue
        try:
            obj = json.loads(raw)
            validate_result(obj, ds, subject, kind, errors, path.name)
            loaded[key] = obj
        except (ValueError, TypeError, AttributeError) as exc:
            errors.append(f"{path.name}: invalid result: {exc}")
    pairs = {}
    for ds, subjects in SUBJECT_LISTS.items():
        pairs[ds] = {}
        for subject in subjects[1:]:
            absent = [kind for kind in ("main", "null") if (ds, subject, kind) not in loaded]
            if absent:
                if unlisted_missing(manifest, ds, subject):
                    errors.append(f"{ds}/s{subject}: unlisted missing {','.join(absent)}")
                out["missing"].append({"dataset": ds, "subject": subject, "files": absent,
                                       "reason": manifest.get(ds, {}).get(str(subject), "not declared")})
                continue
            main, null = (loaded[(ds, subject, kind)]["sessions"] for kind in ("main", "null"))
            if not matching_sessions(main, null):
                errors.append(f"{ds}/s{subject}: main/null retained sessions differ")
                continue
            if all_excluded(main):
                out["excluded_subjects"].append({"dataset": ds, "subject": subject,
                                                "reason": "all sessions excluded"})
            else:
                pairs[ds][subject] = (main, null)
            for sn, sess in main.items():
                if "excluded" in sess:
                    out["excluded_sessions"].append({"dataset": ds, "subject": subject,
                                                     "session": sn, "reason": sess["excluded"]})
                for run in sess.get("excluded_runs", []):
                    out["excluded_runs"].append({"dataset": ds, "subject": subject,
                        "session": sn, "run": run, "reason": sess.get("runs", {}).get(run)})
    if errors:
        out.update(status="job_error", errors=errors)
        return 2, out
    pooled = [ds for ds, rows in pairs.items() if eligible_dataset(len(rows))]
    out["pooled_datasets"] = pooled
    out["datasets"] = {ds: {"n": len(rows), "in_main_pool": ds in pooled,
                            "reason": None if ds in pooled else "fewer than 5 valid subjects"}
                       for ds, rows in pairs.items()}
    gate_subjects = {}
    for ds, rows in pairs.items():
        gate_subjects[ds] = {}
        for subject, (_, null) in rows.items():
            gate_subjects[ds][str(subject)] = {}
            for pn in PIPELINES:
                arm_values = {an: mean([sess[f"null{i}"][f"{pn}/{an}"]["auc"]
                              for sess in null.values() if "excluded" not in sess
                              for i in range(5) if f"null{i}" in sess]) for an in ("R", "C")}
                delta = mean([difference(sess[f"null{i}"][f"{pn}/R"]["auc"],
                                         sess[f"null{i}"][f"{pn}/C"]["auc"])
                              for sess in null.values() if "excluded" not in sess for i in range(5) if f"null{i}" in sess])
                gate_subjects[ds][str(subject)][pn] = {"arms": arm_values, "delta": delta}
    out["gate"] = {}
    for pn in PIPELINES:
        def pooled_control(field, an=None):
            vals = {ds: [(row[pn][field][an] if an else row[pn][field])
                         for row in gate_subjects[ds].values()] for ds in pooled}
            return S.pooled_mean(vals) if vals else None
        delta = pooled_control("delta")
        aucs = {an: pooled_control("arms", an) for an in ("R", "C")}
        anomaly = bool(pooled and (delta_anomaly(delta) or any(auc_anomaly(v) for v in aucs.values())))
        out["gate"][pn] = {"delta": delta, "arms": aucs, "anomaly": anomaly,
                           "status": "evaluated" if pooled else "insufficient"}
    # §7 v4：每个有值的数据集（含只单独报告的）各查一次点估计；主合并里的数据集异常 → 对照异常，
    # 只单独报告的数据集异常 → 只标在它的单独报告上。
    out["gate_datasets"] = {}
    for ds, rows in gate_subjects.items():
        if not rows:
            continue
        out["gate_datasets"][ds] = {}
        for pn in PIPELINES:
            delta = mean([row[pn]["delta"] for row in rows.values()])
            aucs = {an: mean([row[pn]["arms"][an] for row in rows.values()]) for an in ("R", "C")}
            out["gate_datasets"][ds][pn] = {
                "delta": delta, "arms": aucs,
                "anomaly": bool(dataset_delta_anomaly(delta) or any(dataset_auc_anomaly(v) for v in aucs.values()))}
    for pn in PIPELINES:
        flagged = [ds for ds in pooled if out["gate_datasets"][ds][pn]["anomaly"]]
        out["gate"][pn]["dataset_anomalies"] = flagged
        out["gate"][pn]["anomaly"] = bool(out["gate"][pn]["anomaly"] or flagged)
    out["gate_subjects"] = gate_subjects
    out["control_anomaly"] = any(v["anomaly"] for v in out["gate"].values())
    if out["control_anomaly"]:
        out = {"warning": "CONTROL ANOMALY: interpret reported main results with this warning", **out}
    if stop_at_gate(out["control_anomaly"], report_despite_anomaly):
        out["status"] = "control_anomaly"
        return 3, out

    subjects = {}
    secondary_counts = {name: {pn: {ds: 0 for ds in pairs} for pn in PIPELINES}
                        for name in ("Rm_minus_RG", "within_char", "R3_minus_C3")}
    for ds, rows in pairs.items():
        subjects[ds] = {}
        for subject, (main, _) in rows.items():
            kept = [sess for sess in main.values() if "excluded" not in sess]
            subjects[ds][str(subject)] = {}
            for pn in PIPELINES:
                names = ("R", "C", "RG", "Rm") + (("R3", "C3") if ds == "BNCI2014_009" else ())
                arms = {an: mean([sess[f"{pn}/{an}"]["auc"] for sess in kept
                                  if sess[f"{pn}/{an}"]["auc"] is not None]) for an in names}
                row = {"arms": arms, "delta": difference(arms["R"], arms["C"]),
                       "n_sessions": len(kept), "secondary": {}}
                for name, ra, ca, metric in (
                    ("Rm_minus_RG", "Rm", "RG", "auc"),
                    ("within_char", "R", "C", "auc_within_char"),
                    ("R3_minus_C3", "R3", "C3", "auc")):
                    if ra not in names:
                        continue
                    paired = [(sess[f"{pn}/{ra}"].get(metric), sess[f"{pn}/{ca}"].get(metric))
                              for sess in kept]
                    available = [(r, c) for r, c in paired if secondary_pair(r, c)]
                    secondary_counts[name][pn][ds] += len(paired) - len(available)
                    row["secondary"][name] = {
                        "arms": {ra: mean([r for r, _ in available]), ca: mean([c for _, c in available])},
                        "delta": mean([difference(r, c) for r, c in available]),
                        "n_sessions": len(available)}
                subjects[ds][str(subject)][pn] = row
    out["subjects"] = subjects
    out["main"], out["standalone"], out["secondary"] = {}, {}, {}
    for pn in PIPELINES:
        values = {ds: [row[pn]["delta"] for row in subjects[ds].values()] for ds in pooled}
        result = summarize(values, classify=True)
        result["per_dataset"] = S.per_dataset(values) if values else {}
        if not enough_datasets(len(pooled)):
            result["class"] = "insufficient"
        substantial = [ds for ds, item in result["per_dataset"].items() if item["class"] == "substantial"]
        result["heterogeneity_warning"] = (
            f"虚高依赖数据集，在 {', '.join(substantial)} 上 > 0.01"
            if substantial and result["class"] != "substantial" else None)
        out["main"][pn] = result
        for ds in pairs:
            if ds not in pooled:
                vals = [row[pn]["delta"] for row in subjects[ds].values()]
                out["standalone"].setdefault(ds, {})[pn] = (
                    S.per_dataset({ds: vals})[ds] if len(vals) >= 2 else
                    {"mean": mean(vals), "n": len(vals), "ci": None, "class": "insufficient"})
                gd = out["gate_datasets"].get(ds)
                out["standalone"][ds][pn]["control_anomaly"] = bool(gd and gd[pn]["anomaly"])
        for name in secondary_counts:
            # 009 sensitivity is always reported separately, including when downgraded.
            population = ["BNCI2014_009"] if name == "R3_minus_C3" else pooled
            vals = {ds: [row[pn]["secondary"][name]["delta"] for row in subjects[ds].values()
                         if row[pn]["secondary"][name]["delta"] is not None] for ds in population}
            # §6 v5：有值被试 < 5 的数据集不进该项合并，但仍单独报单数据集区间（与 §3 降级口径一致）。
            reported = {ds: v for ds, v in vals.items() if len(v) >= 2}
            vals = {ds: v for ds, v in vals.items() if secondary_eligible(len(v))}
            sec = summarize(vals)
            # 单数据集区间带 t/z 校正、不套判定；只剩一个数据集进合并时，主区间直接用它的单数据集区间。
            sec["per_dataset"] = {ds: {**{k: v for k, v in item.items() if k != "class"},
                                       "pooled": ds in vals}
                                  for ds, item in S.per_dataset(reported).items()} if reported else {}
            if len(vals) == 1:
                sec["ci"] = sec["per_dataset"][next(iter(vals))]["ci"]
            sec["excluded_sessions"] = secondary_counts[name][pn]
            sec["excluded_subjects"] = {ds: [s for s, row in subjects[ds].items()
                if name in row[pn]["secondary"] and row[pn]["secondary"][name]["delta"] is None]
                for ds in pairs}
            sec["pooled_datasets"] = list(vals)
            out["secondary"].setdefault(name, {})[pn] = sec
    out["status"] = "reported" if enough_datasets(len(pooled)) else "insufficient"
    return 0, out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results")
    parser.add_argument("output")
    parser.add_argument("--missing")
    parser.add_argument("--report-despite-anomaly", action="store_true")
    args = parser.parse_args(argv)
    try:
        code, result = aggregate(args.results, args.missing, args.report_despite_anomaly)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        code, result = 2, {"status": "job_error", "errors": [str(exc)]}
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
