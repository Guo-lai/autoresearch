"""Engineering bridge (DEVIATIONS 15): frozen prerun_gate.py writes formal/<ds>/<subj>-<kind>.json,
frozen aggregate.py reads a flat dir of <ds>-s<subj>-<kind>.json. Build that flat dir with symlinks only;
no content is read or changed. Identity inside each file is still checked by aggregate.validate_result."""
import re, sys
from pathlib import Path
src, dst = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
dst.mkdir(parents=True, exist_ok=False)
pat = re.compile(r"([0-9]+)-(main|null)\.json")
n = 0
for d in sorted(p for p in src.iterdir() if p.is_dir()):
    for f in sorted(d.glob("*.json")):
        m = pat.fullmatch(f.name)
        if not m:
            sys.exit(f"unexpected file {f}")
        (dst / f"{d.name}-s{m.group(1)}-{m.group(2)}.json").symlink_to(f)
        n += 1
print(f"linked {n}")
