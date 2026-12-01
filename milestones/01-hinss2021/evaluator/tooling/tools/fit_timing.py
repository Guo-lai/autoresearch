"""Time program_0's fit (and 300 predicts) on the first search episode, as the broker would drive it.

Run inside the agent-cli image with the task venv; thread counts come from the container environment.
Usage: python -I fit_timing.py <task_dir>
"""
import base64
import importlib.util
import os
import sys
import time
from pathlib import Path

task = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("ev", task / "evaluate.py")
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)
root = task / "resources" / "search"
sessions, channels = ev.load_verified_subject(root, ev.load_manifest(root, "search"), 1)
episode = ev.plane_episodes("search")[0]
arrays = ev.episode_arrays(sessions, channels, episode)

spec = importlib.util.spec_from_file_location("p0", task / "program_0" / "src" / "program.py")
p0 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p0)
p0.handle({"op": "reset", "seed": episode["seed"]})
for name in ("train_x", "train_y", "train_rest", "test_rest"):
    a = arrays[name]
    p0.handle({"op": "load", "name": name, "dtype": str(a.dtype), "shape": list(a.shape), "part": 0, "n_parts": 1,
               "data": base64.b64encode(a.tobytes()).decode()})
started = time.monotonic()
p0.handle({"op": "fit", "meta": {}})
fit_s = time.monotonic() - started
started = time.monotonic()
for i in range(300):
    p0.handle({"op": "predict", "shape": list(arrays["test_x"].shape[1:]),
               "x": base64.b64encode(arrays["test_x"][i].tobytes()).decode()})
print(f"OPENBLAS_NUM_THREADS={os.environ.get('OPENBLAS_NUM_THREADS')} fit_s={fit_s:.1f} "
      f"predict_ms={(time.monotonic() - started) / 300 * 1000:.1f}", flush=True)
