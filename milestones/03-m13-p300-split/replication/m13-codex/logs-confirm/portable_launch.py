#!/usr/bin/env python3
"""Run rep_audit.py (hash-checked, file untouched) outside the Windows Codex task dir.

Why: rep_audit.py hard-codes its TMPDIR and second write root to a Windows Codex
task directory on a mounted Windows drive, which does not exist in ar-runner or Docker
(11-09, autopilot/check_portable.sh). This launcher reads the frozen file,
checks its SHA-256 against MANIFEST.json, swaps only that path string (exactly
2 occurrences: TMPDIR line and WORK constant) for $REP_WORK in memory, and
executes it as __main__ with __file__ pointing at the original file, so the
recorded implementation_sha256 is still the frozen hash. Also disables MNE's
config-file lock, as nolock_launch.py does (BI2013a loader). No analysis code
is changed.
Usage: REP_WORK=<writable dir> python portable_launch.py <rep_audit.py> <args...>
"""
import hashlib, json, os, re, sys, types
from pathlib import Path

OLD = "<RUNS_DIR>/<run-id>/work"
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"
new = os.path.normpath(os.environ.get("REP_WORK", ""))
# Keep the write whitelist inside the replication directory, and keep the
# substituted string literal-safe (no quotes or backslashes).
if not re.fullmatch(r"/[A-Za-z0-9_./-]+", new):
    sys.exit("REP_WORK must be an absolute path of [A-Za-z0-9_./-]")
Path(new).mkdir(parents=True, exist_ok=True)
os.environ["TMPDIR"] = new  # before mne import; rep_audit sets it again to the same value

script = Path(sys.argv[1]).resolve()
raw = script.read_bytes()
manifest = json.loads((script.parent / "MANIFEST.json").read_text())
if manifest["files"][script.name]["sha256"] != hashlib.sha256(raw).hexdigest():
    sys.exit(f"hash mismatch for {script}")
src = raw.decode()
if src.count(OLD) != 2:
    sys.exit(f"expected 2 occurrences of the hard-coded work path, found {src.count(OLD)}")
if not Path(new).resolve().is_relative_to(script.parent):
    sys.exit(f"REP_WORK must lie inside {script.parent}")
src = src.replace(OLD, new)
print(json.dumps({"launcher": "portable_launch.py",
                  "launcher_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  "frozen_sha256": hashlib.sha256(raw).hexdigest(),
                  "executed_sha256": hashlib.sha256(src.encode()).hexdigest(),
                  "replaced": {OLD: new}}), file=sys.stderr, flush=True)

import mne.utils.config as _cfg
_cfg._use_filelock = False
sys.argv = [str(script)] + sys.argv[2:]
code = compile(src, str(script), "exec")
main = types.ModuleType("__main__")
main.__file__ = str(script)
sys.modules["__main__"] = main
exec(code, main.__dict__)
