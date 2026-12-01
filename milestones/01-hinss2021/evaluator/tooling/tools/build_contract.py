"""Assemble task_contract.json for the hand-written Hinss2021 task, then validate it with v3 itself.

Copies evaluate.py to evaluate_final.py (byte-identical), hashes every declared file, derives seeds,
reset sequences and exact RPC budgets from the evaluator's own episode list, and runs v3's
load_task_contract plus the drafting lint on the result.

Usage (from the v3 checkout): .venv/bin/python -I <this file> <task_dir>
"""
import hashlib
import importlib.util
import json
import math
import shutil
import sys
from pathlib import Path

V3 = Path.home() / "research/projects/AI-Scientist-v3"


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def rpc_budget(ev, plane):
    calls = 0
    for episode in ev.plane_episodes(plane):
        samples = int(round(episode["window_s"] * ev.SFREQ))
        per_epoch = ev.EPOCH_SAMPLES // samples
        channels = ev.N_CHANNELS - (len(ev.TEMPORAL) if episode["condition"] == "ctrl2" else 0)
        n_train = 3 * 149 * per_epoch
        sizes = (n_train * channels * samples * 4, n_train, 30 * per_epoch * channels * samples * 4,
                 30 * per_epoch * channels * samples * 4)
        loads = sum(math.ceil(size / ev.CHUNK_BYTES) for size in sizes)
        calls += 2 * (1 + loads + 1 + n_train)
    return calls


def metric_names(plane):
    names = ["combined_score", "delta_main", "delta_ctrl2"]
    for condition in ("main", "ctrl2"):
        for line in ("cand", "plain", "rs", "trans"):
            for tag in ("", "_w05", "_w2"):
                names.append(f"{line}_{condition}{tag}")
    names += ["emg_plain", "emg_rs", "emg_trans", "consistency_max_abs_diff", "n_subjects"]
    if plane == "final":
        names += ["verdict_code", "p_main", "p_ctrl2", "ub_main", "ub_ctrl2", "signflip_p_main", "signflip_p_ctrl2"]
    return names


def main(task_dir):
    task_dir = Path(task_dir)
    shutil.copyfile(task_dir / "evaluate.py", task_dir / "evaluate_final.py")
    spec = importlib.util.spec_from_file_location("hinss_eval", task_dir / "evaluate.py")
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)

    def artifact(role, relative, source):
        return {"role": role, "path": relative, "sha256": sha256(task_dir / relative), "source": source}

    artifacts = [
        artifact("preregistration", "preregistration.md", "handwritten"),
        artifact("search_evaluator", "evaluate.py", "handwritten"),
        artifact("final_evaluator", "evaluate_final.py", "handwritten; byte-identical copy of evaluate.py"),
        artifact("capture", "capture.py", "examples/circpack/capture.py"),
        artifact("baseline", "program_0/src/program.py", "handwritten; rs_recenter line"),
        artifact("dependencies", "requirements.txt", "handwritten; versions of the step-1 environment"),
    ]
    for plane, role in (("search", "search_subjects"), ("final", "final_subjects")):
        root = task_dir / "resources" / plane
        artifacts.append(artifact(role, f"resources/{plane}/manifest.json", "derived by tools/build_manifests.py"))
        for path in sorted(p for p in root.rglob("*.set")):
            artifacts.append(artifact(role, path.relative_to(task_dir).as_posix(), "Zenodo 5055046 v2 (CC-BY-SA-4.0)"))

    dependencies = []
    for line in (task_dir / "requirements.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            name, version = line.strip().split("==")
            dependencies.append({"name": name, "version": version})

    seeds = {p: [e["seed"] for e in ev.plane_episodes(p)] for p in ("search", "final")}
    plane_compute = lambda plane: {
        "accelerator": "cpu", "accelerator_model": "none", "gpu_count": 0, "evaluator_gpu_count": 0,
        "candidate_gpu_count": 0, "cpu_cores": 6, "memory_gb": 5, "precision": "float64",
        "wall_clock_seconds": ev.WALL_SECONDS[plane], "max_candidate_rpc_calls": rpc_budget(ev, plane) + 1000,
    }
    contract = {
        "schema_version": 1,
        "canonical_task": {"path": "task.md", "sha256": sha256(task_dir / "task.md")},
        "method": {
            "class": "eeg-cross-session-decoding",
            "description": ("Online session alignment for cross-session 3-class EEG workload decoding on Hinss2021 "
                            "using only the new session's pre-task resting state; a method must beat resting-state "
                            "re-centering in the main condition and in EMG control 2"),
        },
        "candidate": {"interface": "python_rpc_v1:handle", "editable_paths": ["program_0/src"]},
        "evaluators": {"search": "evaluate.py", "final": "evaluate_final.py"},
        "resources": {"search_root": "resources/search", "final_root": "resources/final", "public_artifact_bundle": None},
        "data": {"search_roles": ["search_subjects"], "final_roles": ["final_subjects"]},
        "metrics": {
            "search": [{"name": n, "data_role": "search_subjects"} for n in metric_names("search")],
            "final": [{"name": n, "data_role": "final_subjects"} for n in metric_names("final")],
        },
        "upstream": [],
        "provenance": {"dependencies": dependencies, "artifacts": artifacts},
        "compute": {"search": plane_compute("search"), "final": plane_compute("final")},
        "protocol": {
            "search_seeds": seeds["search"],
            "final_seeds": seeds["final"],
            "search_reset_sequence": [s for s in seeds["search"] for _ in (0, 1)],
            "search_smoke_reset_sequence": [seeds["search"][0]] * 2,
            "final_reset_sequence": [s for s in seeds["final"] for _ in (0, 1)],
            "final_smoke_reset_sequence": [seeds["final"][0]] * 2,
            "baselines": ["plain_tangent_space", "rs_recenter", "transductive_reference"],
            "promotion_rule": "highest_combined_score",
            "search_proxies": [{
                "name": "search_group_nine_subjects",
                "preserves": ("byte-identical evaluator code, data processing, online enforcement, built-in lines, "
                              "metrics and decision statistics"),
                "omits": "the six sealed subjects and the preregistered final verdict",
            }],
        },
        "feedback": {
            "search_visible": [
                "combined_score, delta_main, delta_ctrl2 and every other search metric",
                "per-episode balanced accuracy, confusion matrix, block-permutation rank and online-consistency "
                "difference for the candidate and the built-in lines",
                "summary.json with per-subject values and search-plane statistics",
            ],
            "final_sealed": [
                "final metrics including verdict_code, one-sided p values and upper bounds",
                "per-episode final evidence for the candidate and the built-in lines",
                "summary.json with the preregistered verdict",
            ],
        },
        "publication": {
            "search_is_proxy": True,
            "requires_final_evaluation": True,
            "required_evidence": [
                "Preregistered verdict computed by evaluate_final.py on the six sealed subjects",
                "Per-subject deltas versus rs_recenter in the main condition and EMG control 2",
                "Built-in plain, rs_recenter and transductive lines and EMG control 1 on the same episodes",
                "Online-consistency differences for every episode (two fresh containers, two orders)",
                "Startup content-disjointness checks of the plane's files and epochs",
                "Wall-clock and RPC budget compliance",
            ],
        },
    }
    path = task_dir / "task_contract.json"
    path.write_text(json.dumps(contract, indent=1) + "\n")

    sys.path.insert(0, str(V3))
    from src.investigation.task_contract import load_task_contract
    from src.investigation.task_contract_lint import task_contract_preflight_findings

    loaded = load_task_contract(path)
    findings = task_contract_preflight_findings(path, requirements_path=task_dir / "requirements.txt",
                                                require_explicit_rpc_budgets=True)
    print("contract ok:", loaded.method.class_name, len(artifacts), "artifacts;",
          "rpc budgets", contract["compute"]["search"]["max_candidate_rpc_calls"],
          contract["compute"]["final"]["max_candidate_rpc_calls"])
    print("lint findings:", len(findings))
    for finding in findings:
        print(" -", finding)


if __name__ == "__main__":
    main(sys.argv[1])
