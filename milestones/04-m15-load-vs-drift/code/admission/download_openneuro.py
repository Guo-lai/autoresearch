#!/usr/bin/env python3
"""Download an OpenNeuro dataset from the public S3 bucket using the cached listing (keys + sizes).
Resumable: files already present with the listed size are skipped. Writes <ds>.sha256 next to this script.
Usage: python3 download_openneuro.py <ds> <dest_root> [sub-A,sub-B,...]
With a subject list: only top-level files and those subjects; hashes go to <ds>-<first..last>.sha256."""
import hashlib, json, os, sys, time, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ds, root = sys.argv[1], sys.argv[2]
L = json.load(open(os.path.join(HERE, "cache", f"{ds}_s3list.json")))
SUBS = sys.argv[3].split(",") if len(sys.argv) > 3 else None
if SUBS:
    L = [(k, s) for k, s in L if k.count("/") <= 1 or k.split("/")[1] in SUBS]
TAG = f"{ds}-{SUBS[0]}..{SUBS[-1]}" if SUBS else ds
BASE = "https://s3.amazonaws.com/openneuro.org/"
bad = []
for i, (key, size) in enumerate(L):
    dst = os.path.join(root, key)
    if os.path.exists(dst) and os.path.getsize(dst) == size:
        continue
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    for attempt in range(4):
        try:
            tmp = dst + ".part"
            with urllib.request.urlopen(BASE + urllib.parse.quote(key), timeout=120) as r, open(tmp, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
            if os.path.getsize(tmp) != size:
                raise IOError(f"size {os.path.getsize(tmp)} != {size}")
            os.replace(tmp, dst)
            break
        except Exception as e:
            print("retry", key, e, flush=True)
            time.sleep(5 * (attempt + 1))
    else:
        bad.append(key)
    if i % 50 == 0:
        print(i, len(L), key, flush=True)
with open(os.path.join(HERE, f"{TAG}.sha256"), "w") as out:
    for key, size in L:
        p = os.path.join(root, key)
        if os.path.exists(p):
            h = hashlib.sha256()
            with open(p, "rb") as f:
                for b in iter(lambda: f.read(1 << 20), b""):
                    h.update(b)
            out.write(f"{h.hexdigest()}  {key}\n")
print("missing", len(bad), bad[:10])
sys.exit(1 if bad else 0)
