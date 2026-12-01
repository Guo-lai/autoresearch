"""Copy the S1/S2 EEGLAB files of each group into the task's resources/<plane> tree.

Only the four files MOABB's Hinss2021 loader uses per session (RS, MATBeasy, MATBmed, MATBdiff) are
copied; S3 (unlabelled), RSraw and electrode positions are left out. Files become read-only.
The split is the one drawn on 2026-10-21 (results/split_20261021.json, sha256 b3c0cbcd...).

Usage: python3 -I stage_resources.py <task_dir>
"""
import hashlib
import json
import shutil
import sys
from pathlib import Path

SPLIT_PATH = Path.home() / "research/projects/eeg-step1-hinss2021/results/split_20261021.json"
SPLIT_SHA256 = "b3c0cbcdcdb2322cc949d6bad76513c5a5f9290b9de41635a6c49d170138abbf"
SOURCE = Path.home() / "research/data/mne_data/MNE-neuroergonomics2021-data/zenodo/5055046"
STEMS = ("RS", "MATBeasy", "MATBmed", "MATBdiff")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def main(task_dir):
    if sha256(SPLIT_PATH) != SPLIT_SHA256:
        raise SystemExit("split record hash mismatch")
    split = json.loads(SPLIT_PATH.read_text())
    groups = {"search": split["search"], "final": split["final_sealed"]}
    if set(groups["search"]) & set(groups["final"]):
        raise SystemExit("split groups overlap")
    record = {}
    for plane, subjects in groups.items():
        root = Path(task_dir) / "resources" / plane
        files = {}
        for subject in subjects:
            for session in (1, 2):
                for stem in STEMS:
                    name = f"alldata_sbj{subject:02d}_sess{session}_{stem}.set"
                    source = SOURCE / f"P{subject:02d}" / f"S{session}" / "eeg" / name
                    relative = f"P{subject:02d}/S{session}/{name}"
                    target = root / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if target.exists():
                        target.chmod(0o644)
                    shutil.copyfile(source, target)
                    target.chmod(0o444)
                    digest = sha256(target)
                    if digest != sha256(source):
                        raise SystemExit(f"copy mismatch: {relative}")
                    files[relative] = {"sha256": digest, "bytes": target.stat().st_size}
        record[plane] = {"subjects": subjects, "files": files}
    hashes = {p: {f["sha256"] for f in r["files"].values()} for p, r in record.items()}
    if hashes["search"] & hashes["final"]:
        raise SystemExit("a file hash appears in both groups")
    out = Path(task_dir).parent.parent.parent / "v3-gate4-hinss" / "logs" / "staged_files.json"
    out.write_text(json.dumps(record, indent=1))
    print({p: (len(r["subjects"]), len(r["files"])) for p, r in record.items()}, out)


if __name__ == "__main__":
    main(sys.argv[1])
