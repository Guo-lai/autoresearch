"""Write resources/{search,final}/manifest.json using the evaluator's own loader and hashes.

Runs inside the task venv (v3 image, --network none). Each manifest holds its own group's file
hashes and per-session epoch digests, plus the other group's file hashes and per-epoch hashes so
that each plane can prove content disjointness while reading only its own root.
Loading the sealed group's EEG here computes hashes only; no decoding or accuracy is produced.

Usage: python -I build_manifests.py <task_dir> <staged_files.json>
"""
import importlib.util
import json
import sys
from pathlib import Path


def main(task_dir, staged_path):
    task_dir = Path(task_dir)
    spec = importlib.util.spec_from_file_location("hinss_eval", task_dir / "evaluate.py")
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    staged = json.loads(Path(staged_path).read_text())
    content = {}
    for plane in ("search", "final"):
        root = task_dir / "resources" / plane
        if tuple(staged[plane]["subjects"]) != ev.SUBJECTS[plane]:
            raise SystemExit(f"staged {plane} subjects differ from the evaluator split")
        digests, epochs = {}, []
        for subject in ev.SUBJECTS[plane]:
            for session in (1, 2):
                blocks, _ = ev.load_session(root, subject, session)
                hashes = ev.epoch_hashes(blocks)
                flat = [h for _, key in ev.FILES for h in hashes[key]]
                digests[f"P{subject:02d}/S{session}"] = ev.session_digest(flat)
                epochs.extend(flat)
        if len(set(epochs)) != len(epochs):
            raise SystemExit(f"duplicated epoch content inside {plane}")
        content[plane] = dict(digests=digests, epochs=epochs)
    if set(content["search"]["epochs"]) & set(content["final"]["epochs"]):
        raise SystemExit("epoch content shared between groups")
    for plane, other in (("search", "final"), ("final", "search")):
        manifest = dict(
            schema=ev.MANIFEST_SCHEMA,
            plane=plane,
            subjects=list(ev.SUBJECTS[plane]),
            split_record_sha256=ev.SPLIT_RECORD_SHA256,
            dataset=dict(source="Zenodo 5055046 v2 (Hinss et al., neuroergonomics 2021)",
                         license="CC-BY-SA-4.0",
                         note="S1/S2 RS, MATBeasy, MATBmed, MATBdiff .set files copied unchanged from the "
                              "md5-verified zips; 2 s epochs, 61 channels, 250 Hz, released preprocessing"),
            files=staged[plane]["files"],
            session_digests=content[plane]["digests"],
            other_group=dict(plane=other, subjects=list(ev.SUBJECTS[other]),
                             file_sha256=sorted(f["sha256"] for f in staged[other]["files"].values()),
                             epoch_sha256=sorted(content[other]["epochs"])),
        )
        path = task_dir / "resources" / plane / "manifest.json"
        path.write_text(json.dumps(manifest, indent=1, sort_keys=True) + "\n")
        print(plane, len(manifest["files"]), len(manifest["session_digests"]),
              len(manifest["other_group"]["epoch_sha256"]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
