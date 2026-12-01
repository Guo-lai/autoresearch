# v3-gate4-hinss

Work area for gate 4 (hand-written v3 task: Hinss2021 online session alignment).
The task directory itself lives at `<PROJECTS_DIR>/AI-Scientist-v3/examples/hinss2021_online_alignment/`.
This folder holds build tooling, tests and logs that must not ship inside the task.

- `tools/stage_resources.py`  copy the S1/S2 `.set` files into `resources/{search,final}` and hash them
- `tools/build_manifests.py`  run inside the task venv: per-epoch content hashes -> `resources/*/manifest.json`
- `tools/build_contract.py`   assemble `task_contract.json` from the task tree
- `tests/`                    enforcement tests (stateful / batch-dependent candidates must be rejected)
- `logs/`                     run logs
