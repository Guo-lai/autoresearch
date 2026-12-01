#!/usr/bin/env python3
"""Run rep_audit.py unchanged, with MNE's config-file lock disabled.

Why: MOABB's BI2013a loader reads meta.yml through mne.utils.config._open_lock,
which opens <file>.lock for writing in the shared data directory; rep_audit.py's
write guard (correctly) refuses writes outside its output roots, so all 23
BI2013a confirmation subjects failed with PermissionError (11-09 runner-small.log).
The lock only serialises concurrent writers of the same yml; here the file is
only read. This launcher touches no analysis code: same file, same hash.
Usage: python nolock_launch.py <rep_audit.py> <args...>
"""
import os, runpy, sys
for _k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_k] = "1"
import mne.utils.config as _cfg
_cfg._use_filelock = False
script = sys.argv[1]
sys.argv = sys.argv[1:]
runpy.run_path(script, run_name="__main__")
