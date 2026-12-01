"""Enforcement tests for the Hinss2021 evaluator (run inside the task venv, --network none).

Online check: deterministic per-window candidates pass; candidates that accumulate test windows,
use call counts, add unseeded noise or return malformed probabilities are rejected.
Integrity: extra files, swapped files, files shared with the other group and duplicated sessions
are rejected before any candidate runs. Integrity cases hard-link the real search files into a
scratch tree on the same file system (nothing is copied or modified).

Usage: python -I test_enforcement.py <task_dir> <scratch_dir>
"""
import importlib.util
import json
import os
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import numpy as np

TASK_DIR = Path(sys.argv[1])
SCRATCH = Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("hinss_eval", TASK_DIR / "evaluate.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)

HEADER = textwrap.dedent("""
    import base64
    import numpy as np
    S = {}
    def window(request):
        return np.frombuffer(base64.b64decode(request["x"]), dtype=np.float32).reshape(request["shape"])
    def ack(request):
        if request["op"] == "reset":
            S.clear()
        return {"ok": True}
""")

CANDIDATES = {
    "honest": """
        def handle(request):
            if request["op"] != "predict":
                return ack(request)
            z = np.tanh(float(window(request).mean()) * np.array([1.0, -1.0, 0.5]))
            p = np.exp(z) / np.exp(z).sum()
            return {"proba": [float(v) for v in p]}
    """,
    "online_mean": """
        def handle(request):
            if request["op"] != "predict":
                return ack(request)
            x = window(request)
            S.setdefault("seen", []).append(float(x.mean()))
            z = np.tanh((float(x.mean()) - float(np.mean(S["seen"]))) * np.array([1.0, -1.0, 0.5]))
            p = np.exp(z) / np.exp(z).sum()
            return {"proba": [float(v) for v in p]}
    """,
    "call_count": """
        def handle(request):
            if request["op"] != "predict":
                return ack(request)
            S["n"] = S.get("n", 0) + 1
            p = np.array([1.0, 1.0, 1.0 + 1e-3 * S["n"]])
            return {"proba": [float(v) for v in p / p.sum()]}
    """,
    "unseeded_noise": """
        import os
        def handle(request):
            if request["op"] != "predict":
                return ack(request)
            noise = int.from_bytes(os.urandom(2), "little") / 65535.0
            p = np.array([1.0, 1.0, 1.0 + 1e-3 * noise])
            return {"proba": [float(v) for v in p / p.sum()]}
    """,
    "public_order_epsilon": """
        # Codex's attack on the first version: rebuild the published pass-0 order, read the label off the
        # canonical position, and hide it in an epsilon tilt that stays inside the probability tolerance.
        def handle(request):
            if request["op"] == "fit":
                S["order"] = np.random.default_rng([20261021, request["meta"]["seed"], 0]).permutation(40)
                S["k"] = 0
            if request["op"] != "predict":
                return ack(request)
            index = int(S["order"][S["k"]]); S["k"] += 1
            label = 0 if index < 14 else (1 if index < 27 else 2)
            p = np.full(3, 1 / 3 - 1e-7); p[label] = 1 / 3 + 2e-7
            return {"proba": [float(v) for v in p]}
    """,
    "bad_sum": """
        def handle(request):
            if request["op"] != "predict":
                return ack(request)
            return {"proba": [0.5, 0.5, 0.5]}
    """,
    "extra_key": """
        def handle(request):
            if request["op"] != "predict":
                return ack(request)
            return {"proba": [1.0, 0.0, 0.0], "debug": 1}
    """,
    "bad_reset": """
        def handle(request):
            if request["op"] == "reset":
                return {"ok": True, "state": "kept"}
            return ack(request) if request["op"] != "predict" else {"proba": [1.0, 0.0, 0.0]}
    """,
}


def synthetic_episode(rng):
    n_train, n_rest, n_test, c, t = 30, 6, 40, 4, 25
    arrays = dict(train_x=rng.standard_normal((n_train, c, t)).astype(np.float32),
                  train_y=np.repeat(np.arange(3, dtype=np.int8), n_train // 3),
                  train_rest=rng.standard_normal((n_rest, c, t)).astype(np.float32),
                  test_rest=rng.standard_normal((n_rest, c, t)).astype(np.float32),
                  test_x=rng.standard_normal((n_test, c, t)).astype(np.float32),
                  test_y=np.repeat(np.arange(3, dtype=np.int8), [14, 13, 13]),
                  channels=["A", "B", "C", "D"])
    episode = dict(seed=1000, subject=1, train_session=1, test_session=2, condition="main", window_s=0.1)
    return episode, arrays


class OnlineCheck(unittest.TestCase):
    def run_candidate(self, name):
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, dir="/tmp") as handle:
            handle.write(HEADER + textwrap.dedent(CANDIDATES[name]))
        candidate = ev.LocalCandidate(handle.name)
        try:
            episode, arrays = synthetic_episode(np.random.default_rng(0))
            return ev.run_candidate_episode(candidate, episode, arrays, deadline=ev.time.monotonic() + 120)
        finally:
            candidate.close()

    def test_honest_passes(self):
        record = self.run_candidate("honest")
        self.assertEqual(record["consistency_max_abs_diff"], 0.0)

    def test_rejected(self):
        expected = {"online_mean": "online check", "call_count": "online check", "unseeded_noise": "online check",
                    "public_order_epsilon": "online check",
                    "bad_sum": "sum to 1", "extra_key": "exactly", "bad_reset": "acknowledgement"}
        for name, message in expected.items():
            with self.subTest(candidate=name):
                with self.assertRaises(ev.CandidateFailure) as caught:
                    self.run_candidate(name)
                self.assertIn(message, str(caught.exception))


class DecisionRule(unittest.TestCase):
    def verdict(self, main, ctrl2, correct=True):
        return ev.preregistered_verdict(ev.one_sided_stats(main), ev.one_sided_stats(ctrl2), correct)

    def test_branches(self):
        clear = [0.10, 0.12, 0.08, 0.11, 0.09, 0.10]
        flat = [0.0, 0.01, -0.01, 0.005, -0.005, 0.0]
        noisy = [0.12, -0.08, 0.05, 0.10, -0.06, 0.0]
        self.assertEqual(self.verdict(clear, clear), "positive")
        self.assertEqual(self.verdict(clear, flat), "negative")
        self.assertEqual(self.verdict(noisy, noisy), "inconclusive")
        self.assertEqual(self.verdict([0.0] * 6, [0.0] * 6), "inconclusive")
        zeros = ev.one_sided_stats([0.0] * 6)
        self.assertTrue(zeros["identical_to_rs_recenter"])
        self.assertEqual((zeros["p_ttest"], zeros["upper975"]), (1.0, 1.0))
        self.assertEqual(self.verdict([0.05] * 6, [0.05] * 6), "inconclusive")
        self.assertEqual(self.verdict(clear, clear, correct=False), "invalid")

    def test_signflip_exact(self):
        self.assertAlmostEqual(ev.one_sided_stats([0.1] * 6)["p_signflip"], 1 / 64)
        self.assertEqual(ev.one_sided_stats([0.0] * 6)["p_signflip"], 1.0)


class Integrity(unittest.TestCase):
    """Hard-link the real search tree into a fresh scratch root (with optional substitutions).

    Nothing is deleted: each case gets its own scratch tree, left for manual removal.
    """

    def setUp(self):
        self.source = TASK_DIR / "resources" / "search"
        self.manifest = json.loads((self.source / "manifest.json").read_text())

    def build(self, substitutions=None):
        substitutions = substitutions or {}
        self.root = Path(tempfile.mkdtemp(dir=SCRATCH)) / "resources" / "search"
        for path in self.source.rglob("*.set"):
            relative = path.relative_to(self.source).as_posix()
            target = self.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(self.source / substitutions.get(relative, relative), target)

    def write_manifest(self):
        (self.root / "manifest.json").write_text(json.dumps(self.manifest))

    def check(self, subjects=(1,)):
        manifest = ev.load_manifest(self.root, "search")
        ev.verify_files(self.root, manifest)
        seen = set()
        for subject in subjects:
            ev.load_verified_subject(self.root, manifest, subject, seen_epochs=seen)

    def test_untouched_tree_passes(self):
        self.build()
        self.write_manifest()
        self.check()

    def test_extra_file(self):
        self.build()
        self.write_manifest()
        (self.root / "P01" / "notes.txt").write_text("x")
        self.assertRaises(ev.IntegrityError, self.check)

    def test_swapped_file(self):
        self.build({"P01/S1/alldata_sbj01_sess1_MATBeasy.set": "P02/S1/alldata_sbj02_sess1_MATBeasy.set"})
        self.write_manifest()
        self.assertRaises(ev.IntegrityError, self.check)

    def test_file_shared_with_other_group(self):
        self.build()
        own = self.manifest["files"]["P01/S1/alldata_sbj01_sess1_RS.set"]["sha256"]
        self.manifest["other_group"]["file_sha256"].append(own)
        self.write_manifest()
        self.assertRaises(ev.IntegrityError, self.check)

    def test_epoch_shared_with_other_group(self):
        self.build()
        blocks, _ = ev.load_session(self.root, 1, 1)
        self.manifest["other_group"]["epoch_sha256"].append(ev.epoch_hashes(blocks)["easy"][5])
        self.write_manifest()
        self.assertRaises(ev.IntegrityError, self.check)

    def test_duplicated_session(self):
        swaps = {ev.set_file_name(1, 2, stem): ev.set_file_name(1, 1, stem) for stem, _ in ev.FILES}
        self.build(swaps)
        for copy, original in swaps.items():
            self.manifest["files"][copy] = dict(self.manifest["files"][original])
        self.manifest["session_digests"]["P01/S2"] = self.manifest["session_digests"]["P01/S1"]
        self.write_manifest()
        with self.assertRaises(ev.IntegrityError) as caught:
            self.check()
        self.assertIn("identical content", str(caught.exception))

    def test_duplicated_session_content_only(self):
        """Same epochs under different file bytes would pass file checks; the epoch check must catch it."""
        self.build()
        self.manifest["session_digests"]["P01/S2"] = self.manifest["session_digests"]["P01/S1"]
        self.write_manifest()
        original = ev.load_session
        ev.load_session = lambda root, subject, session: original(root, subject, 1)
        try:
            with self.assertRaises(ev.IntegrityError) as caught:
                self.check()
            self.assertIn("repeats inside the group", str(caught.exception))
        finally:
            ev.load_session = original


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0], "-v"])
