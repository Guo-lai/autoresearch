#!/usr/bin/env python3
"""Hinss2021 online session alignment: sealed evaluator for both planes.

evaluate.py and evaluate_final.py are byte-identical. The plane comes from the file name
(evaluate.py -> search, evaluate_final.py -> final) and must agree with TASK_EVALUATION_PLANE
when the harness sets it. Each plane reads only resources/<plane>.

Startup integrity (any failure exits 3 without metrics):
  * every file under resources/<plane> matches manifest.json (sha256 and size, no extra or missing files);
  * the plane's subjects equal the drawn split, and its file hashes are disjoint from the other group's;
  * after loading, every 2 s epoch is hashed: per-session digests must match the manifest, no epoch may
    repeat inside the group, and none may appear in the other group's epoch-hash list.

One episode = (subject, direction, condition, window). The candidate gets, after a reset that restarts
its container: the training session's labelled task windows, the training session's resting-state
windows and the test session's resting-state windows (the 1 min eyes-open block recorded before the
test session's task). It never receives a batch of test task data: each test window is sent alone, in an
order drawn from operating-system entropy at run time (not derivable from any public seed). Every episode
runs twice in two fresh containers with two independent orders; for every window the two predicted
classes must be identical and the probabilities must agree within PROBA_ATOL, so dependence on
previously seen test windows (online accumulation, order, block or time) that changes a class or moves
a probability by more than PROBA_ATOL between the two orders makes the run incorrect. This cannot prove
that no state is kept; the promoted program's source is audited as well.
After a candidate failure the remaining declared resets are still issued, so that, while the broker is
alive and time remains, the harness sees the complete reset sequence and keeps a scored incorrect result.

Condition "main" is the released 61-channel 1-40 Hz data. Condition "ctrl2" (EMG control 2) is applied
here, not by the candidate: the 8 temporal channels are removed and every window is low-passed at
25 Hz on its own (zero-phase, 8th-order Butterworth). No preprocessing uses labels or test order.

Built-in lines (evaluator-owned, same episode arrays as the candidate):
  plain          tangent space at the training mean + logistic regression (lower bound)
  rs_recenter    each session whitened by the Riemannian mean of its own resting-state windows
                 (the line the candidate must beat; program_0 implements it through the RPC interface)
  transductive   each session whitened by the mean of its own unlabelled task windows (reference only;
                 candidates may not use test task data)
  emg proxy      EMG control 1: 25-40 Hz log power of the 8 temporal channels, aligned like each line
                 (reported only)

Scoring and the preregistered decision rule are described in preregistration.md.
"""

import os

for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_name] = "1"  # forced, not defaulted: main + pool workers stay within the CPU quota (no BLAS oversubscription)

import argparse
import base64
import hashlib
import importlib.util
import json
import math
import multiprocessing
import queue
import signal
import subprocess
import sys
import tempfile
import threading
import time
import warnings
from itertools import permutations
from pathlib import Path

import numpy as np

PLANE_BY_FILE = {"evaluate.py": "search", "evaluate_final.py": "final"}
SUBJECTS = {"search": (1, 2, 3, 4, 7, 10, 12, 13, 14), "final": (5, 6, 8, 9, 11, 15)}
SPLIT_RECORD_SHA256 = "b3c0cbcdcdb2322cc949d6bad76513c5a5f9290b9de41635a6c49d170138abbf"
MANIFEST_SCHEMA = "hinss2021-online-alignment-manifest/1"

SFREQ = 250.0
EPOCH_SAMPLES = 500
N_CHANNELS = 61
FILES = (("RS", "rest"), ("MATBeasy", "easy"), ("MATBmed", "medium"), ("MATBdiff", "diff"))
EXPECTED_EPOCHS = {"rest": 30, "easy": 149, "medium": 149, "diff": 149}
CLASSES = ("easy", "medium", "diff")
TEMPORAL = ("FT7", "FT8", "FT9", "FT10", "T7", "T8", "TP7", "TP8")
CONDITIONS = ("main", "ctrl2")
WINDOWS_S = (0.5, 2.0)
DIRECTIONS = ((1, 2), (2, 1))
LINES = ("plain", "rs_recenter", "transductive")

PROBA_ATOL = 1e-6
CHUNK_BYTES = 24 * 1024 * 1024
WALL_SECONDS = {"search": 3600, "final": 3600}
FINISH_RESERVE_SECONDS = 120
TIMEOUTS = {"reset": 120.0, "load": 120.0, "fit": 900.0, "predict": 60.0}
BASELINE_WORKERS = 3
SENTINEL = -1.0

SESOI = 0.04
ALPHA = 0.05
VERDICT_CODES = {"invalid": 0, "negative": 1, "inconclusive": 2, "positive": 3}


class IntegrityError(RuntimeError):
    """Task data or manifest does not match what this plane may see."""


class CandidateFailure(RuntimeError):
    """The candidate broke the protocol, timed out or violated the online check."""


def episode_seed(subject, direction_index, condition_index, window_index):
    return subject * 1000 + direction_index * 100 + condition_index * 10 + window_index


def plane_episodes(plane):
    episodes = []
    for subject in SUBJECTS[plane]:
        for d, (train_session, test_session) in enumerate(DIRECTIONS):
            for c, condition in enumerate(CONDITIONS):
                for w, window_s in enumerate(WINDOWS_S):
                    episodes.append(dict(seed=episode_seed(subject, d, c, w), subject=subject,
                                         train_session=train_session, test_session=test_session,
                                         condition=condition, window_s=window_s))
    return episodes


# ============================================================
# Integrity and data loading
# ============================================================

def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def session_digest(epoch_hashes):
    return hashlib.sha256("\n".join(epoch_hashes).encode()).hexdigest()


def set_file_name(subject, session, stem):
    return f"P{subject:02d}/S{session}/alldata_sbj{subject:02d}_sess{session}_{stem}.set"


def load_manifest(root, plane):
    with open(root / "manifest.json", encoding="utf-8") as handle:
        manifest = json.load(handle)
    other = "final" if plane == "search" else "search"
    if manifest.get("schema") != MANIFEST_SCHEMA or manifest.get("plane") != plane:
        raise IntegrityError("manifest schema or plane mismatch")
    if tuple(manifest.get("subjects", ())) != SUBJECTS[plane]:
        raise IntegrityError("manifest subjects differ from the drawn split")
    if manifest.get("split_record_sha256") != SPLIT_RECORD_SHA256:
        raise IntegrityError("manifest split record hash mismatch")
    other_group = manifest.get("other_group", {})
    if other_group.get("plane") != other or tuple(other_group.get("subjects", ())) != SUBJECTS[other]:
        raise IntegrityError("manifest other-group record mismatch")
    if set(SUBJECTS[plane]) & set(SUBJECTS[other]):
        raise IntegrityError("search and final subjects overlap")
    return manifest


def verify_files(root, manifest):
    """Hash every file in this plane's root; the set must equal the manifest exactly."""
    expected = manifest["files"]
    present = {}
    for path in sorted(root.rglob("*")):
        relative = path.relative_to(root).as_posix()
        if path.is_symlink():
            raise IntegrityError(f"symlink in resources: {relative}")
        if path.is_file() and relative != "manifest.json":
            present[relative] = path
    if set(present) != set(expected):
        raise IntegrityError("resource files differ from the manifest")
    wanted = {set_file_name(s, session, stem) for s in manifest["subjects"]
              for session in (1, 2) for stem, _ in FILES}
    if set(expected) != wanted:
        raise IntegrityError("manifest does not list exactly the S1/S2 files of the plane subjects")
    own_hashes = set()
    for relative, path in present.items():
        record = expected[relative]
        if path.stat().st_size != record["bytes"] or sha256_file(path) != record["sha256"]:
            raise IntegrityError(f"resource file hash mismatch: {relative}")
        own_hashes.add(record["sha256"])
    if len(own_hashes) != len(present):
        raise IntegrityError("two resource files have identical content")
    if own_hashes & set(manifest["other_group"]["file_sha256"]):
        raise IntegrityError("a resource file also belongs to the other group")


def load_session(root, subject, session):
    """Read the four EEGLAB files of one session as float32 microvolts, shape (n, 61, 500)."""
    import mne

    blocks, channels = {}, None
    for stem, key in FILES:
        epochs = mne.io.read_epochs_eeglab(str(root / set_file_name(subject, session, stem)), verbose="error")
        if epochs.info["sfreq"] != SFREQ:
            raise IntegrityError(f"unexpected sampling rate in P{subject:02d} S{session} {stem}")
        if set(epochs.get_channel_types()) != {"eeg"}:
            raise IntegrityError("non-EEG channel in a .set file")
        names = list(epochs.ch_names)
        if channels is None:
            channels = names
        elif names != channels:
            raise IntegrityError("channel order differs between files of one session")
        x = (epochs.get_data(copy=True) * 1e6).astype(np.float32)
        if x.shape != (EXPECTED_EPOCHS[key], N_CHANNELS, EPOCH_SAMPLES):
            raise IntegrityError(f"unexpected epoch array shape {x.shape} in P{subject:02d} S{session} {stem}")
        blocks[key] = np.ascontiguousarray(x)
    if not set(TEMPORAL) <= set(channels):
        raise IntegrityError("temporal channels missing")
    return blocks, channels


def epoch_hashes(blocks):
    return {key: [hashlib.sha256(epoch.tobytes()).hexdigest() for epoch in blocks[key]] for _, key in FILES}


def load_verified_subject(root, manifest, subject, seen_epochs=None):
    """Load S1 and S2 of a subject and check them against the manifest's content hashes."""
    other_epochs = set(manifest["other_group"]["epoch_sha256"])
    sessions, channels = {}, None
    for session in (1, 2):
        blocks, names = load_session(root, subject, session)
        if channels is None:
            channels = names
        elif names != channels:
            raise IntegrityError("channel order differs between sessions")
        hashes = epoch_hashes(blocks)
        flat = [h for _, key in FILES for h in hashes[key]]
        if session_digest(flat) != manifest["session_digests"][f"P{subject:02d}/S{session}"]:
            raise IntegrityError(f"epoch content digest mismatch for P{subject:02d} S{session}")
        if len(set(flat)) != len(flat) or set(flat) & other_epochs:
            raise IntegrityError(f"duplicated epoch content in P{subject:02d} S{session}")
        if seen_epochs is not None:
            if set(flat) & seen_epochs:
                raise IntegrityError(f"epoch content of P{subject:02d} S{session} repeats inside the group")
            seen_epochs.update(flat)
        sessions[session] = blocks
    return sessions, channels


# ============================================================
# Episode arrays (shared by the candidate and the built-in lines)
# ============================================================

def cut_windows(x, window_s):
    samples = int(round(window_s * SFREQ))
    per_epoch = EPOCH_SAMPLES // samples
    n, c, _ = x.shape
    return np.ascontiguousarray(
        x[:, :, : per_epoch * samples].reshape(n, c, per_epoch, samples).transpose(0, 2, 1, 3)
        .reshape(n * per_epoch, c, samples))


def lowpass_each_window(x):
    """Zero-phase 25 Hz low-pass applied to every window on its own (no labels, no neighbours)."""
    from scipy.signal import butter, sosfiltfilt

    sos = butter(8, 25.0, btype="lowpass", fs=SFREQ, output="sos")
    return sosfiltfilt(sos, x.astype(np.float64), axis=-1).astype(np.float32)


def condition_view(blocks, channels, condition, window_s):
    """Return per-block windows for one condition; ctrl2 drops temporal channels and low-passes."""
    if condition == "main":
        keep = list(range(len(channels)))
    else:
        keep = [i for i, name in enumerate(channels) if name not in TEMPORAL]
    view = {}
    for _, key in FILES:
        windows = cut_windows(blocks[key][:, keep, :], window_s)
        view[key] = lowpass_each_window(windows) if condition == "ctrl2" else windows
    return view, [channels[i] for i in keep]


def episode_arrays(sessions, channels, episode):
    train_view, used = condition_view(sessions[episode["train_session"]], channels,
                                      episode["condition"], episode["window_s"])
    test_view, _ = condition_view(sessions[episode["test_session"]], channels,
                                  episode["condition"], episode["window_s"])
    labels = lambda view: np.concatenate([np.full(len(view[k]), i, dtype=np.int8) for i, k in enumerate(CLASSES)])
    return dict(
        train_x=np.concatenate([train_view[k] for k in CLASSES]),
        train_y=labels(train_view),
        train_rest=train_view["rest"],
        test_rest=test_view["rest"],
        test_x=np.concatenate([test_view[k] for k in CLASSES]),
        test_y=labels(test_view),
        channels=used,
    )


def emg_features(blocks, channels, window_s):
    """EMG control 1 features: 25-40 Hz log power of the temporal channels, per window."""
    from scipy.signal import butter, sosfiltfilt

    sos = butter(4, [25.0, 40.0], btype="bandpass", fs=SFREQ, output="sos")
    idx = [channels.index(name) for name in TEMPORAL]
    feats = {}
    for _, key in FILES:
        windows = cut_windows(blocks[key][:, idx, :], window_s).astype(np.float64)
        feats[key] = np.log(np.var(sosfiltfilt(sos, windows, axis=-1), axis=2))
    return feats


# ============================================================
# Built-in lines
# ============================================================

def oas_covariances(x):
    from pyriemann.estimation import Covariances

    return Covariances(estimator="oas").fit_transform(x.astype(np.float64))


def whiten(covs, reference):
    from pyriemann.geometry.base import invsqrtm

    inverse_root = invsqrtm(reference)
    return inverse_root @ covs @ inverse_root


def riemann_mean(covs):
    from pyriemann.geometry.mean import mean_riemann

    return mean_riemann(covs)


def tangent_logistic():
    from pyriemann.tangentspace import TangentSpace
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    return make_pipeline(TangentSpace(metric="riemann"), LogisticRegression(C=1.0, max_iter=5000))


def scaled_logistic():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=5000))


def fit_predict(pipe, train_features, train_y, test_features):
    pipe.fit(train_features, train_y)
    proba = pipe.predict_proba(test_features)
    return np.asarray(pipe.classes_)[proba.argmax(1)]


def covariance_line(line, arrays):
    c_train, c_test = oas_covariances(arrays["train_x"]), oas_covariances(arrays["test_x"])
    if line == "rs_recenter":
        c_train = whiten(c_train, riemann_mean(oas_covariances(arrays["train_rest"])))
        c_test = whiten(c_test, riemann_mean(oas_covariances(arrays["test_rest"])))
    elif line == "transductive":
        c_train, c_test = whiten(c_train, riemann_mean(c_train)), whiten(c_test, riemann_mean(c_test))
    return fit_predict(tangent_logistic(), c_train, arrays["train_y"], c_test)


def emg_line(line, train_feats, test_feats):
    train = np.concatenate([train_feats[k] for k in CLASSES])
    test = np.concatenate([test_feats[k] for k in CLASSES])
    if line == "rs_recenter":
        train, test = train - train_feats["rest"].mean(0), test - test_feats["rest"].mean(0)
    elif line == "transductive":
        train, test = train - train.mean(0), test - test.mean(0)
    y_train = np.concatenate([np.full(len(train_feats[k]), i) for i, k in enumerate(CLASSES)])
    return fit_predict(scaled_logistic(), train, y_train, test)


def score_predictions(y_true, y_pred):
    confusion = np.zeros((3, 3), dtype=int)
    np.add.at(confusion, (y_true.astype(int), y_pred.astype(int)), 1)
    recall = confusion / confusion.sum(axis=1, keepdims=True)
    values = [float(np.mean([recall[k, p[k]] for k in range(3)])) for p in permutations(range(3))]
    rank = 1 + sum(v >= values[0] - 1e-12 for v in values[1:])
    return dict(bacc=values[0], confusion=confusion.tolist(), block_perm_rank=int(rank))


def blas_threads():
    """Thread counts of the BLAS/OpenMP pools actually loaded in this process (printed to stderr)."""
    from threadpoolctl import threadpool_info
    return sorted({f"{info['internal_api']}={info['num_threads']}" for info in threadpool_info()})


def builtin_subject(task_source_dir, plane, subject):
    """Worker: all built-in lines for one subject (loads and re-verifies its own data)."""
    warnings.filterwarnings("ignore")
    root = Path(task_source_dir) / "resources" / plane
    manifest = load_manifest(root, plane)
    sessions, channels = load_verified_subject(root, manifest, subject)
    out = {}
    for episode in plane_episodes(plane):
        if episode["subject"] != subject:
            continue
        arrays = episode_arrays(sessions, channels, episode)
        record = {line: score_predictions(arrays["test_y"], covariance_line(line, arrays)) for line in LINES}
        if episode["condition"] == "main":
            tr = emg_features(sessions[episode["train_session"]], channels, episode["window_s"])
            te = emg_features(sessions[episode["test_session"]], channels, episode["window_s"])
            record["emg"] = {line: score_predictions(arrays["test_y"], emg_line(line, tr, te)) for line in LINES}
        out[episode["seed"]] = record
    return out, blas_threads()


# ============================================================
# Candidate transport
# ============================================================

_LOCAL_WORKER = r"""
import importlib.util, json, sys
from contextlib import redirect_stdout
spec = importlib.util.spec_from_file_location("frozen_candidate", sys.argv[1])
module = importlib.util.module_from_spec(spec)
with redirect_stdout(sys.stderr):
    spec.loader.exec_module(module)
for raw in sys.stdin.buffer:
    try:
        with redirect_stdout(sys.stderr):
            value = module.handle(json.loads(raw))
        line = json.dumps({"ok": True, "value": value}, allow_nan=False, separators=(",", ":"))
    except Exception as exc:
        line = json.dumps({"ok": False, "value": f"{type(exc).__name__}: {exc}"})
    sys.stdout.write(line + "\n")
    sys.stdout.flush()
"""


class LocalCandidate:
    """Development transport: one subprocess per reset, mirroring the broker's fresh containers."""

    def __init__(self, program_path):
        self.program_path = program_path
        self.process = None
        self.resets = 0
        handle, self.worker_path = tempfile.mkstemp(prefix="cand_worker_", suffix=".py")
        with os.fdopen(handle, "w") as stream:
            stream.write(_LOCAL_WORKER)
        self.responses = queue.Queue()

    def _start(self):
        self.stop()
        environment = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "TZ") if k in os.environ}
        environment.update(HOME="/tmp", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
                           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
        self.process = subprocess.Popen(
            [sys.executable, "-I", self.worker_path, self.program_path], stdin=subprocess.PIPE,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=environment, start_new_session=True)
        self.responses = queue.Queue()
        stdout, responses = self.process.stdout, self.responses
        self.reader = threading.Thread(target=lambda: [responses.put(line) for line in stdout] + [responses.put(None)],
                                       daemon=True)
        self.reader.start()

    def call(self, request, timeout):
        if request.get("op") == "reset":
            self.resets += 1
            self._start()
        self.process.stdin.write(json.dumps(request, allow_nan=False, separators=(",", ":")).encode() + b"\n")
        self.process.stdin.flush()
        try:
            line = self.responses.get(timeout=timeout)
        except queue.Empty:
            raise TimeoutError("candidate operation timed out") from None
        if line is None:
            raise RuntimeError("candidate process exited")
        message = json.loads(line)
        if not message["ok"]:
            raise RuntimeError(str(message["value"]))
        return message["value"]

    def stop(self):
        if self.process is not None:
            if self.process.poll() is None:
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except OSError:
                    pass
                self.process.wait(timeout=10)
            self.reader.join(timeout=10)
            for stream in (self.process.stdin, self.process.stdout):
                try:
                    stream.close()
                except OSError:
                    pass
        self.process = None

    def close(self):
        self.stop()
        try:
            os.unlink(self.worker_path)
        except OSError:
            pass


class BrokerCandidate:
    """Harness broker: each reset restarts the isolated candidate container."""

    def __init__(self, program_path):
        spec = importlib.util.spec_from_file_location("candidate_proxy", program_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self._handle = module.handle
        self.resets = 0

    def call(self, request, timeout):
        if request.get("op") == "reset":  # the broker bounds resets itself; it rejects an operation timeout here
            self.resets += 1
            return self._handle(request)
        return self._handle(request, timeout_seconds=timeout)

    def close(self):
        pass


def encode_array(x):
    return base64.b64encode(np.ascontiguousarray(x).tobytes()).decode("ascii")


def require_ack(response):
    if type(response) is not dict or set(response) != {"ok"} or response["ok"] is not True:
        raise CandidateFailure("invalid acknowledgement")


def checked_proba(response):
    if type(response) is not dict or set(response) != {"proba"}:
        raise CandidateFailure("predict must return exactly {'proba': [p_easy, p_medium, p_diff]}")
    proba = response["proba"]
    if (type(proba) is not list or len(proba) != 3
            or any(isinstance(p, bool) or not isinstance(p, (int, float)) for p in proba)):
        raise CandidateFailure("proba must be a list of three numbers")
    values = np.asarray(proba, dtype=np.float64)
    if not np.all(np.isfinite(values)) or np.any(values < 0) or abs(values.sum() - 1.0) > 1e-6:
        raise CandidateFailure("proba must be finite, non-negative and sum to 1")
    return values


def run_pass(candidate, episode, arrays, order, deadline):
    def call(request, kind):
        timeout = min(TIMEOUTS[kind], deadline - time.monotonic())
        if timeout <= 0:
            raise CandidateFailure("evaluation wall budget exhausted")
        try:
            return candidate.call(request, timeout)
        except CandidateFailure:
            raise
        except Exception as exc:
            if time.monotonic() >= deadline:  # the per-call timeout was cut to the remaining wall budget
                raise CandidateFailure(f"evaluation wall budget exhausted during {kind}") from exc
            raise CandidateFailure(f"{kind} failed: {type(exc).__name__}") from exc

    require_ack(call({"op": "reset", "seed": episode["seed"]}, "reset"))
    for name in ("train_x", "train_y", "train_rest", "test_rest"):
        payload = np.ascontiguousarray(arrays[name]).tobytes()
        parts = [payload[i:i + CHUNK_BYTES] for i in range(0, len(payload), CHUNK_BYTES)]
        for index, part in enumerate(parts):
            require_ack(call({"op": "load", "name": name, "dtype": str(arrays[name].dtype),
                              "shape": list(arrays[name].shape), "part": index, "n_parts": len(parts),
                              "data": base64.b64encode(part).decode("ascii")}, "load"))
    meta = {"sfreq": SFREQ, "window_s": episode["window_s"], "condition": episode["condition"],
            "channels": arrays["channels"], "classes": list(CLASSES), "seed": episode["seed"]}
    require_ack(call({"op": "fit", "meta": meta}, "fit"))
    proba = np.full((len(arrays["test_x"]), 3), np.nan)
    shape = list(arrays["test_x"].shape[1:])
    for index in order:
        proba[index] = checked_proba(call({"op": "predict", "shape": shape,
                                           "x": encode_array(arrays["test_x"][index])}, "predict"))
    return proba


def failure_type(message):
    """Coarse class of a CandidateFailure message, for the evidence."""
    if message.startswith("evaluation wall budget exhausted"):
        return "wall_budget_exhausted"
    if message.startswith("online check failed"):
        return "online_check_failed"
    if " failed: " in message:
        return message.split(" failed: ", 1)[0] + "_failed"  # reset/load/fit/predict timeout or crash
    return "invalid_response"


def run_candidate_episode(candidate, episode, arrays, deadline):
    started = time.monotonic()
    passes = []
    for _ in (0, 1):
        order = np.random.default_rng().permutation(len(arrays["test_x"]))  # fresh OS entropy, never published
        passes.append(run_pass(candidate, episode, arrays, order, deadline))
    max_diff = float(np.max(np.abs(passes[0] - passes[1])))
    flips = int(np.sum(passes[0].argmax(1) != passes[1].argmax(1)))
    if flips or not max_diff <= PROBA_ATOL:
        raise CandidateFailure(f"online check failed: outputs depend on presentation order "
                               f"({flips} class changes, max probability difference {max_diff:.3g})")
    record = score_predictions(arrays["test_y"], passes[0].argmax(1))
    record.update(consistency_max_abs_diff=max_diff, duration_seconds=time.monotonic() - started,
                  predictions="".join(str(int(k)) for k in passes[0].argmax(1)))
    return record


# ============================================================
# Aggregation and the preregistered decision rule
# ============================================================

def one_sided_stats(deltas):
    """One-sided paired t (H1 mean > 0), the simultaneous 97.5% upper bound and a sign-flip p
    (exact under the null that each difference is symmetric about 0)."""
    from scipy import stats

    d = np.asarray(deltas, dtype=np.float64)
    n, mean = len(d), float(d.mean())
    sd = float(d.std(ddof=1)) if n > 1 else 0.0
    identical = bool(np.all(d == 0))  # reported only: equal sample scores do not make the population delta 0
    if n < 2 or sd < 1e-12:  # degenerate spread, all-zero deltas included: no inference either way
        p_t, upper = 1.0, 1.0
    else:
        p_t = float(stats.ttest_1samp(d, 0.0, alternative="greater").pvalue)
        upper = min(1.0, mean + float(stats.t.ppf(1 - ALPHA / 2, n - 1)) * sd / math.sqrt(n))
    signs = np.array(np.meshgrid(*[[1.0, -1.0]] * n)).reshape(n, -1).T
    p_sign = float(np.mean(signs @ np.abs(d) >= d.sum() - 1e-12))
    return dict(n=n, mean=mean, sd=sd, p_ttest=p_t, upper975=upper, p_signflip=p_sign,
                n_improved=int((d > 0).sum()), identical_to_rs_recenter=identical)


def preregistered_verdict(stats_main, stats_ctrl2, correct):
    if not correct:
        return "invalid"
    if stats_main["p_ttest"] < ALPHA and stats_ctrl2["p_ttest"] < ALPHA:
        return "positive"
    if stats_main["upper975"] < SESOI or stats_ctrl2["upper975"] < SESOI:
        return "negative"
    return "inconclusive"


def mean_over(records, subjects, condition, line, window=None, emg=False):
    """Per-subject mean over directions (and windows unless one is given)."""
    values = []
    for subject in subjects:
        cells = [r for r in records if r["subject"] == subject and r["condition"] == condition
                 and (window is None or r["window_s"] == window)]
        source = (lambda r: r["builtin"]["emg"][line]) if emg else (
            (lambda r: r["candidate"]) if line == "candidate" else (lambda r: r["builtin"][line]))
        values.append(float(np.mean([source(r)["bacc"] for r in cells])) if cells else math.nan)
    return np.asarray(values)


def finite_mean(values):
    return float(values.mean()) if len(values) and np.all(np.isfinite(values)) else SENTINEL


def aggregate(plane, records, candidate_ok):
    subjects = sorted({r["subject"] for r in records})
    metrics, table = {}, {}
    for condition in CONDITIONS:
        for line in ("plain", "rs_recenter", "transductive") + (("candidate",) if candidate_ok else ()):
            table[(condition, line, None)] = mean_over(records, subjects, condition, line)
            for window in WINDOWS_S:
                table[(condition, line, window)] = mean_over(records, subjects, condition, line, window)
    short = {"plain": "plain", "rs_recenter": "rs", "transductive": "trans", "candidate": "cand"}
    wtag = {None: "", 0.5: "_w05", 2.0: "_w2"}
    for condition in CONDITIONS:
        for line in ("candidate", "plain", "rs_recenter", "transductive"):
            for window in (None,) + WINDOWS_S:
                key = f"{short[line]}_{condition}{wtag[window]}"
                metrics[key] = finite_mean(table[(condition, line, window)]) if (condition, line, window) in table else SENTINEL
    for line in LINES:
        metrics[f"emg_{short[line]}"] = finite_mean(mean_over(records, subjects, "main", line, emg=True))
    complete = candidate_ok and all(np.all(np.isfinite(v)) for v in table.values())
    stats = {}
    for condition in CONDITIONS:
        if complete:
            delta = table[(condition, "candidate", None)] - table[(condition, "rs_recenter", None)]
            stats[condition] = one_sided_stats(delta)
            stats[condition]["per_subject_delta"] = dict(zip(map(str, subjects), map(float, delta)))
            metrics[f"delta_{condition}"] = float(delta.mean())
        else:
            metrics[f"delta_{condition}"] = SENTINEL
    metrics["combined_score"] = (min(metrics["delta_main"], metrics["delta_ctrl2"]) if complete else SENTINEL)
    metrics["consistency_max_abs_diff"] = (max(r["candidate"]["consistency_max_abs_diff"] for r in records)
                                           if candidate_ok else SENTINEL)
    metrics["n_subjects"] = float(len(subjects))
    verdict = preregistered_verdict(stats["main"], stats["ctrl2"], True) if complete else "invalid"
    if plane == "final":
        metrics["verdict_code"] = float(VERDICT_CODES[verdict])
        for condition in CONDITIONS:
            s = stats.get(condition)
            metrics[f"p_{condition}"] = s["p_ttest"] if s else SENTINEL
            metrics[f"ub_{condition}"] = s["upper975"] if s else SENTINEL
            metrics[f"signflip_p_{condition}"] = s["p_signflip"] if s else SENTINEL
    per_subject = {str(s): {f"{c}/{line}{wtag[w]}": (float(table[(c, line, w)][i])
                                                     if math.isfinite(table[(c, line, w)][i]) else None)
                            for (c, line, w) in table} for i, s in enumerate(subjects)}
    summary = dict(plane=plane, subjects=subjects, statistics=stats, per_subject=per_subject,
                   verdict=verdict if plane == "final" else None,
                   search_plane_preview=verdict if plane == "search" else None,
                   rule=dict(endpoint="per-subject mean balanced accuracy over 2 directions x 2 windows",
                             contrast="candidate minus rs_recenter, conditions main and ctrl2",
                             test="one-sided paired t-test, alpha 0.05, both conditions",
                             negative="not positive and a simultaneous one-sided 97.5% upper bound < 0.04 "
                                      "in either condition (excludes 'both conditions >= 0.04')",
                             sesoi=SESOI, alpha=ALPHA))
    return metrics, summary


# ============================================================
# Main
# ============================================================

def write_json(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle, allow_nan=False, separators=(",", ":"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--program_path", required=True)
    parser.add_argument("--results_dir", required=True)
    args = parser.parse_args()
    warnings.filterwarnings("ignore")
    started = time.monotonic()

    plane = PLANE_BY_FILE.get(Path(__file__).name)
    if plane is None or os.environ.get("TASK_EVALUATION_PLANE", plane) != plane:
        print("evaluator_plane_mismatch", file=sys.stderr)
        return 3
    smoke = os.environ.get("AGENTIC_TASK_DRAFT_SMOKE") == "1"
    qualification = os.environ.get("AGENTIC_TASK_QUALIFICATION") == "1"
    deadline = started + WALL_SECONDS[plane] - FINISH_RESERVE_SECONDS
    task_source_dir = Path(os.environ.get("TASK_SOURCE_DIR", Path(__file__).resolve().parent))
    root = task_source_dir / "resources" / plane
    results_dir = Path(args.results_dir)
    results_dir.mkdir(parents=True, exist_ok=True)

    try:
        manifest = load_manifest(root, plane)
        verify_files(root, manifest)
        episodes = plane_episodes(plane)
        if smoke:
            episodes = episodes[:1]
        subjects = sorted({e["subject"] for e in episodes})
        seen = set()
        data = {s: load_verified_subject(root, manifest, s, seen_epochs=seen) for s in subjects}
    except (IntegrityError, OSError, KeyError, ValueError) as exc:
        print(f"integrity_failure {type(exc).__name__}: {str(exc)[:300]}", file=sys.stderr)
        return 3

    context = multiprocessing.get_context("spawn")
    pool = context.Pool(min(BASELINE_WORKERS, len(subjects)))
    pending = {s: pool.apply_async(builtin_subject, (str(task_source_dir), plane, s)) for s in subjects}

    use_broker = args.program_path == "/broker-code/candidate_proxy.py" and "AGENTIC_CANDIDATE_SOCKET" in os.environ
    candidate = BrokerCandidate(args.program_path) if use_broker else LocalCandidate(args.program_path)
    candidate_records, failure, failure_info = {}, None, None
    position = 0
    try:
        for position, episode in enumerate(episodes, 1):
            sessions, channels = data[episode["subject"]]
            arrays = episode_arrays(sessions, channels, episode)
            candidate_records[episode["seed"]] = run_candidate_episode(candidate, episode, arrays, deadline)
    except CandidateFailure as exc:
        failure = str(exc)[:300]
        failure_info = dict(type=failure_type(failure), message=failure, failed_at_episode=position,
                            episodes_total=len(episodes), evaluator_elapsed_seconds=time.monotonic() - started)
        print(f"candidate_failure {failure}", file=sys.stderr)
        # Issue the rest of the declared reset sequence so the harness can keep this scored incorrect result
        # (only while the broker is alive and time remains; otherwise the harness discards the evaluation).
        for seed in [e["seed"] for e in episodes for _ in (0, 1)][candidate.resets:]:
            if time.monotonic() > deadline + FINISH_RESERVE_SECONDS / 2:
                break
            try:
                candidate.call({"op": "reset", "seed": seed}, TIMEOUTS["reset"])
            except Exception:  # the broker records the seed on receipt; a bad acknowledgement does not matter here
                continue
    finally:
        candidate.close()

    try:
        builtin, worker_threads = {}, set()
        for subject, result in pending.items():
            scores, threads = result.get(timeout=max(1.0, deadline + FINISH_RESERVE_SECONDS / 2 - time.monotonic()))
            builtin.update(scores)
            worker_threads.update(threads)
    except Exception as exc:
        pool.terminate()
        print(f"builtin_failure {type(exc).__name__}: {str(exc)[:300]}", file=sys.stderr)
        return 3
    pool.close()
    pool.join()

    candidate_ok = failure is None and len(candidate_records) == len(episodes)
    records = []
    for episode in episodes:
        record = dict(episode, builtin={k: v for k, v in builtin[episode["seed"]].items()})
        if episode["seed"] in candidate_records:
            record["candidate"] = candidate_records[episode["seed"]]
        records.append(record)
    metrics, summary = aggregate(plane, records, candidate_ok)
    other_root = task_source_dir / "resources" / ("final" if plane == "search" else "search")
    summary.update(candidate_failure=failure, elapsed_seconds=time.monotonic() - started,
                   smoke=smoke, episodes=len(episodes), transport="broker" if use_broker else "local",
                   other_plane_root_entries=len(list(other_root.iterdir())) if other_root.is_dir() else None,
                   blas_threads=dict(evaluator=blas_threads(), builtin_workers=sorted(worker_threads)))

    # Candidate failure and run diagnostics go into the evidence (the only free-form promoted file), so the next
    # search round and later audits see why an evaluation was incorrect; stderr is not kept on success paths.
    evaluator_info = dict(candidate_failure=failure_info, elapsed_seconds=summary["elapsed_seconds"],
                          wall_budget_seconds=WALL_SECONDS[plane] - FINISH_RESERVE_SECONDS,
                          candidate_seconds_total=sum(r["duration_seconds"] for r in candidate_records.values()),
                          episodes_completed=len(candidate_records), episodes_total=len(episodes),
                          transport=summary["transport"], smoke=smoke, blas_threads=summary["blas_threads"],
                          other_plane_root_entries=summary["other_plane_root_entries"])
    evidence = []
    for i, record in enumerate(records):
        cand = record.get("candidate")
        solution = {k: record[k] for k in ("subject", "train_session", "test_session", "condition", "window_s")}
        solution.update(builtin=record["builtin"], candidate=cand)
        if i == 0:
            solution["evaluator"] = evaluator_info
        if cand is None and failure_info is not None:
            solution["candidate_failure"] = failure_info
        evidence.append(dict(seed=record["seed"], score=cand["bacc"] if cand else SENTINEL,
                             correct=bool(cand) and candidate_ok,
                             duration_seconds=max(0.0, cand["duration_seconds"]) if cand else 0.0,
                             solution=solution))
    write_json(results_dir / "metrics.json", metrics)
    write_json(results_dir / "correct.json", {"correct": candidate_ok})
    write_json(results_dir / "evaluation_evidence.json", {"schema_version": 1, "episodes": evidence})
    # v3 promotes only metrics/correct/evaluation_evidence(/qualification) from a results dir; the per-subject
    # summary is rebuilt from evaluation_evidence.json by aggregate() (v3-gates-20261020/rebuild_summary.py).
    diagnostics = {k: summary[k] for k in ("plane", "search_plane_preview", "verdict", "candidate_failure",
                                          "elapsed_seconds", "smoke", "episodes", "transport",
                                          "other_plane_root_entries", "blas_threads")}
    print("evaluator_diagnostics " + json.dumps(diagnostics, separators=(",", ":")), file=sys.stderr)
    if qualification:
        write_json(results_dir / "qualification.json", {"schema_version": 1, "feasible": candidate_ok})
    print(f"done plane={plane} correct={candidate_ok} combined_score={metrics['combined_score']:.4f} "
          f"elapsed={summary['elapsed_seconds']:.0f}s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
