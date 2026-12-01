"""Synthetic JSON counterexamples; no EEG, models, audit import, or downloads."""
import importlib
import json
import math
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import aggregate as A

WORK = Path(tempfile.gettempdir()) / "m13-tests-aggregate"


def arm(value):
    return {"auc": value, "auc_within_char": value,
            "flags_any_nonfinite": False, "flags_any_constant_scores": False,
            "n_skipped_small_train": 0}


class Fixture:
    def __init__(self, root):
        self.root = Path(root)
        self.results = self.root / "results"
        self.results.mkdir()
        self.out = self.root / "out.json"
        self.manifest = self.root / "missing.json"
        self.datasets = list(A.SUBJECT_LISTS)[:3]
        self.ids = {}
        missing = {}
        for ds, ids in A.SUBJECT_LISTS.items():
            self.ids[ds] = list(ids[1:6]) if ds in self.datasets else []
            missing[ds] = {str(s): "synthetic fixture: deliberately unavailable"
                           for s in ids[1:] if s not in self.ids[ds]}
            for s in self.ids[ds]:
                for kind in ("main", "null"):
                    sessions = {}
                    for sn, r in (("0", 0.8), ("1", 0.6)):
                        cells = {f"{p}/{a}": arm(v) for p in A.PIPELINES
                                 for a, v in (("R", r), ("C", 0.6), ("RG", 0.55),
                                              ("Rm", 0.58), ("R3", 0.75), ("C3", 0.65))}
                        sessions[sn] = (cells if kind == "main" else
                                        {f"null{i}": {f"{p}/{a}": arm(0.5)
                                         for p in A.PIPELINES for a in ("R", "C")}
                                         for i in range(5)})
                    self.write(ds, s, kind, {"dataset": ds, "subject": s,
                               "engineering": False, "null": kind == "null", "seeds": [0, 1, 2, 3, 4],
                               "versions": dict(A.VERSIONS), "sessions": sessions})
        self.manifest.write_text(json.dumps(missing))
        self.missing = missing

    def path(self, ds, s, kind):
        return self.results / f"{ds}-s{s}-{kind}.json"

    def write(self, ds, s, kind, obj):
        self.path(ds, s, kind).write_text(json.dumps(obj))

    def edit(self, ds, s, kind, func):
        obj = json.loads(self.path(ds, s, kind).read_text())
        func(obj)
        self.write(ds, s, kind, obj)

    def run(self, override=False, missing=True):
        argv = [str(self.results), str(self.out)]
        if missing:
            argv += ["--missing", str(self.manifest)]
        if override:
            argv += ["--report-despite-anomaly"]
        code = A.main(argv)
        return code, json.loads(self.out.read_text())

    def omit(self, ds, s):
        for kind in ("main", "null"):
            self.path(ds, s, kind).unlink()
        self.missing[ds][str(s)] = "synthetic missing subject"
        self.manifest.write_text(json.dumps(self.missing))

    def anomaly(self, r=0.51, c=0.49):
        for ds in self.datasets:
            for s in self.ids[ds]:
                def edit(obj):
                    for sess in obj["sessions"].values():
                        for draw in sess.values():
                            for p in A.PIPELINES:
                                draw[p + "/R"]["auc"] = r
                                draw[p + "/C"]["auc"] = c
                self.edit(ds, s, "null", edit)


def check(name, f):
    ds = f.datasets[0]
    s = f.ids[ds][0]
    if name == "arithmetic":
        code, out = f.run()
        assert code == 0
        row = out["subjects"][ds][str(s)]["P1"]
        assert math.isclose(row["arms"]["R"], 0.7)
        assert math.isclose(row["delta"], 0.1)
        assert math.isclose(out["main"]["P1"]["mean"], 0.1)
        assert out["main"]["P1"]["class"] == "substantial"
        assert len(out["input_sha256"]) == 30
        sec = out["secondary"]
        assert math.isclose(sec["Rm_minus_RG"]["P1"]["mean"], 0.03)
        assert math.isclose(sec["within_char"]["P1"]["mean"], 0.1)
        assert math.isclose(sec["R3_minus_C3"]["P1"]["mean"], 0.1)
    elif name == "missing_unlisted":
        f.path(ds, s, "null").unlink()
        code, out = f.run()
        assert code == 2 and "main" not in out and out["status"] == "job_error"
    elif name == "missing_listed":
        f.omit(ds, s)
        code, out = f.run()
        assert code == 0 and str(s) not in out["subjects"][ds]
        assert any(x["subject"] == s and x["reason"] == "synthetic missing subject"
                   for x in out["missing"])
    elif name == "development":
        for kind in ("main", "null"):
            obj = json.loads(f.path(ds, s, kind).read_text())
            obj["subject"] = A.SUBJECT_LISTS[ds][0]
            f.write(ds, obj["subject"], kind, obj)
        code, out = f.run()
        assert code == 2 and "main" not in out
    elif name in ("version", "mode", "nonfinite_flag", "constant_flag", "bad_auc", "none_auc"):
        def edit(obj):
            if name == "version":
                obj["versions"]["mne"] = "wrong"
            elif name == "mode":
                obj["engineering"] = True
            else:
                row = obj["sessions"]["0"]["P1/R"]
                if name == "nonfinite_flag":
                    row["flags_any_nonfinite"] = True
                elif name == "constant_flag":
                    row["flags_any_constant_scores"] = True
                else:
                    row["auc"] = None if name == "none_auc" else float("inf")
        f.edit(ds, s, "main", edit)
        code, out = f.run()
        assert code == 2 and "main" not in out
    elif name == "four_subjects":
        f.omit(ds, s)
        code, out = f.run()
        assert code == 0 and ds not in out["pooled_datasets"]
        assert out["datasets"][ds]["n"] == 4
        assert "P1" in out["standalone"][ds]
    elif name == "two_datasets":
        for s0 in f.ids[ds]:
            f.omit(ds, s0)
        code, out = f.run()
        assert code == 0 and out["main"]["P1"]["class"] == "insufficient"
    elif name in ("gate", "override", "auc_gate"):
        f.anomaly(0.53, 0.53) if name == "auc_gate" else f.anomaly()
        code, out = f.run(override=name == "override")
        assert out["control_anomaly"] is True
        if name == "override":
            assert code == 0 and "main" in out
            assert out["report_despite_anomaly"] is True
            assert next(iter(out)) == "warning"
        else:
            assert code == 3 and "main" not in out and "subjects" not in out
    elif name == "gate_boundary":
        f.anomaly(0.51, 0.50)
        code, out = f.run()
        assert code == 0 and out["control_anomaly"] is False
        f.anomaly(0.52, 0.52)
        code, out = f.run()
        assert code == 0 and out["control_anomaly"] is False
    elif name == "rg_none":
        def edit(obj):
            obj["sessions"]["0"]["P1/RG"]["auc"] = None
            obj["sessions"]["0"]["P1/RG"]["n_skipped_small_train"] = 1
        f.edit(ds, s, "main", edit)
        code, out = f.run()
        assert code == 0
        row = out["subjects"][ds][str(s)]["P1"]
        assert math.isclose(row["delta"], 0.1)
        assert math.isclose(row["secondary"]["Rm_minus_RG"]["delta"], 0.03)
        assert out["secondary"]["Rm_minus_RG"]["P1"]["excluded_sessions"][ds] == 1
    elif name == "secondary_min":
        # One subject loses RG in every session -> 4 subjects with a value -> dataset leaves Rm-RG only.
        def edit(obj):
            for sess in obj["sessions"].values():
                sess["P1/RG"]["auc"] = None
                sess["P1/RG"]["n_skipped_small_train"] = 1
        f.edit(ds, s, "main", edit)
        code, out = f.run()
        assert code == 0 and ds in out["pooled_datasets"]
        assert ds not in out["secondary"]["Rm_minus_RG"]["P1"]["pooled_datasets"]
        assert ds in out["secondary"]["within_char"]["P1"]["pooled_datasets"]
        # §6 v5：降级的数据集仍单独报区间，标 pooled=False；次分析不套判定类别
        sec = out["secondary"]["Rm_minus_RG"]["P1"]
        assert sec["per_dataset"][ds]["pooled"] is False and sec["per_dataset"][ds]["ci"] is not None
        assert all(item["pooled"] for d, item in sec["per_dataset"].items() if d != ds)
        assert "class" not in sec
    elif name == "seeds":
        f.edit(ds, s, "main", lambda obj: obj.update(seeds=[0]))
        code, out = f.run()
        assert code == 2 and "main" not in out
    elif name == "all_excluded":
        for kind in ("main", "null"):
            f.edit(ds, s, kind, lambda obj: obj.update(
                sessions={"0": {"excluded": "synthetic structural failure"}}))
        code, out = f.run()
        assert code == 0 and str(s) not in out["subjects"][ds]
        assert any(x["dataset"] == ds and x["subject"] == s for x in out["excluded_subjects"])
    elif name == "null_shape":
        f.edit(ds, s, "null", lambda obj: obj["sessions"]["0"].pop("null4"))
        code, out = f.run()
        assert code == 2 and "main" not in out
    elif name == "paired_sessions":
        f.edit(ds, s, "null", lambda obj: obj["sessions"].pop("1"))
        code, out = f.run()
        assert code == 2 and "main" not in out
    elif name == "null_arithmetic":
        def edit(obj):
            for i in range(5):
                obj["sessions"]["0"][f"null{i}"]["P1/R"]["auc"] = 0.49 + i * 0.002
                obj["sessions"]["1"][f"null{i}"]["P1/R"]["auc"] = 0.50 + i * 0.002
        for ds0 in f.datasets:
            for s0 in f.ids[ds0]:
                f.edit(ds0, s0, "null", edit)
        code, out = f.run()
        assert code == 0
        assert math.isclose(out["gate"]["P1"]["delta"], -0.001, abs_tol=1e-12)
    elif name == "dataset_equal":
        # Four usable subjects: this dataset must not contaminate the gate.
        f.omit(ds, s)
        for s0 in f.ids[ds][1:]:
            f.edit(ds, s0, "null", lambda obj: [
                draw.update({f"{p}/R": arm(0.9) for p in A.PIPELINES})
                for sess in obj["sessions"].values() for draw in sess.values()])
        code, out = f.run()
        assert code == 0 and out["control_anomaly"] is False
        assert out["standalone"][ds]["P1"]["control_anomaly"] is True
    elif name in ("dataset_gate", "dataset_auc_gate"):
        # One pooled dataset is off; the equal-weight pooled point estimate stays inside the pooled gate.
        r, c = (0.53, 0.50) if name == "dataset_gate" else (0.535, 0.535)
        for s0 in f.ids[ds]:
            f.edit(ds, s0, "null", lambda obj: [
                draw.update({f"{p}/R": arm(r) for p in A.PIPELINES} | {f"{p}/C": arm(c) for p in A.PIPELINES})
                for sess in obj["sessions"].values() for draw in sess.values()])
        code, out = f.run()
        assert not A.delta_anomaly(out["gate"]["P1"]["delta"])
        assert not any(A.auc_anomaly(v) for v in out["gate"]["P1"]["arms"].values())
        assert code == 3 and out["gate"]["P1"]["dataset_anomalies"] == [ds] and "main" not in out
    elif name == "r3_interval":
        ds9 = "BNCI2014_009"
        for i, s0 in enumerate(f.ids[ds9]):
            def edit(obj, i=i):
                for sess in obj["sessions"].values():
                    sess["P1/R3"]["auc"] = 0.70 + 0.02 * i
            f.edit(ds9, s0, "main", edit)
        code, out = f.run()
        sec = out["secondary"]["R3_minus_C3"]["P1"]
        vals = {ds9: [row["P1"]["secondary"]["R3_minus_C3"]["delta"] for row in out["subjects"][ds9].values()]}
        assert code == 0 and sec["ci"] == list(A.S.per_dataset(vals)[ds9]["ci"])
        plain = A.S.ci(A.S.boot(vals))
        assert sec["ci"][1] - sec["ci"][0] > plain[1] - plain[0]
        assert "class" not in sec["per_dataset"][ds9]
    else:
        raise ValueError(name)


CASES = ("arithmetic", "missing_unlisted", "missing_listed", "development", "version",
         "mode", "nonfinite_flag", "constant_flag", "bad_auc", "none_auc", "four_subjects",
         "two_datasets", "gate", "override", "auc_gate", "gate_boundary", "rg_none", "all_excluded",
         "null_shape", "paired_sessions", "null_arithmetic", "dataset_equal", "secondary_min", "seeds",
         "dataset_gate", "dataset_auc_gate", "r3_interval")


def run_tests():
    fails = []
    WORK.mkdir(parents=True, exist_ok=True)
    for name in CASES:
        with tempfile.TemporaryDirectory(prefix="aggregate-", dir=WORK) as root:
            try:
                check(name, Fixture(root))
            except AssertionError:
                fails.append(name)
            except Exception as exc:
                fails.append(f"ERROR {name}: {type(exc).__name__}: {exc}")
    return fails


MUTATIONS = {
    "delta_disabled": ("difference", lambda r, c: 0.0),
    "missing_check_disabled": ("unlisted_missing", lambda *args: False),
    "missing_allowlist_disabled": ("is_declared_missing", lambda *args: False),
    "development_check_disabled": ("is_development", lambda *args: False),
    "version_check_disabled": ("valid_versions", lambda *args: True),
    "mode_check_disabled": ("valid_mode", lambda *args: True),
    "nonfinite_flag_disabled": ("bad_flags", lambda row: row.get("flags_any_constant_scores", False)),
    "constant_flag_disabled": ("bad_flags", lambda row: row.get("flags_any_nonfinite", False)),
    "auc_check_disabled": ("valid_auc", lambda *args: True),
    "dataset_minimum_disabled": ("eligible_dataset", lambda n: n > 0),
    "dataset_count_disabled": ("enough_datasets", lambda n: True),
    "null_delta_gate_disabled": ("delta_anomaly", lambda *args: False),
    "inclusive_gate_boundary": ("delta_anomaly", lambda value: abs(value) >= 0.01),
    "null_auc_gate_disabled": ("auc_anomaly", lambda *args: False),
    "gate_stop_disabled": ("stop_at_gate", lambda *args: False),
    "override_disabled": ("stop_at_gate", lambda anomaly, override: anomaly),
    "rg_pair_filter_disabled": ("secondary_pair", lambda *args: True),
    "all_excluded_disabled": ("all_excluded", lambda *args: False),
    "null_draw_check_disabled": ("valid_draws", lambda *args: True),
    "session_pair_check_disabled": ("matching_sessions", lambda *args: True),
    "secondary_minimum_disabled": ("secondary_eligible", lambda n: n > 0),
    "seed_check_disabled": ("valid_seeds", lambda *args: True),
    "dataset_delta_gate_disabled": ("dataset_delta_anomaly", lambda *args: False),
    "dataset_auc_gate_disabled": ("dataset_auc_anomaly", lambda *args: False),
}


if __name__ == "__main__":
    fails = run_tests()
    print("base:", "PASS" if not fails else fails)
    ok = not fails
    if "--mutations" in sys.argv:
        for name, (target, replacement) in MUTATIONS.items():
            importlib.reload(A)
            with patch.object(A, target, replacement):
                failures = run_tests()
            # A crash is not evidence that a counterexample assertion caught a bug.
            caught = any(not f.startswith("ERROR ") for f in failures)
            print(f"mutation {name}:", "caught" if caught else "MISSED")
            ok &= caught
    sys.exit(0 if ok else 1)
