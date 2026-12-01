"""Run v3's own task-runtime preparation on the hand-written task: build .venv, evaluate program_0
through the real candidate broker (fresh container per reset), validate outputs.

Usage (from the v3 checkout): .venv/bin/python -I -B <this file> <task_dir> <results_dir> [--smoke]
"""
import logging
import sys
import time
from pathlib import Path

V3 = Path.home() / "research/projects/AI-Scientist-v3"
sys.path.insert(0, str(V3))

from src.investigation.task_runtime import prepare_task_runtime_report  # noqa: E402


def main(task_dir, results_dir, smoke):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    started = time.time()
    archive = {}
    if not smoke:  # v3 only archives baseline outputs of a production (non-smoke) evaluation
        root = Path(results_dir)  # v3 mkdirs retained/ itself and archives into a new archive/
        root.mkdir(parents=True, exist_ok=False)
        archive = dict(baseline_results_dir=root / "archive", retained_results_dir=root / "retained")
    report = prepare_task_runtime_report(
        Path(task_dir), timeout_seconds=7200, containerize=True,
        container_image="agentic-scientist/agent-cli:latest", container_network="bridge",
        draft_smoke=smoke, **archive,
    )
    print("REPORT", report, "elapsed_s", round(time.time() - started, 1), flush=True)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--smoke" in sys.argv[3:])
