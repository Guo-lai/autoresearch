"""Recompute onset bounds and marker alignment in eight ds003420 v1.0.2 recordings."""
import argparse
import csv
import io
import itertools
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from urllib.request import urlopen

SNAPSHOT = "https://openneuro.org/crn/datasets/ds003420/snapshots/1.0.2/files/"
EXTENSIONS = ("events.tsv", "eeg.vhdr", "eeg.vmrk", "eeg.json")


def fetch(record, extension):
    name = f"{record}_{extension}".replace("/", ":")
    with urlopen(SNAPSHOT + name, timeout=90) as response:
        return response.read()


def trigger_runs(markers):
    """Collapse successive samples carrying the same trigger into a single run."""
    runs = []
    for line in io.StringIO(markers):
        if not line.startswith("Mk"):
            continue
        kind, code, sample, size, channel = line.split("=", 1)[1].strip().split(",")
        if kind != "trigger" or code not in {"D249", "D250"}:
            continue
        sample = int(sample)
        if runs and sample <= runs[-1][1]:
            raise ValueError("Trigger positions must increase within a recording")
        if runs and code == runs[-1][2] and sample == runs[-1][1] + 1:
            runs[-1][1] = sample
        else:
            runs.append([sample, sample, code])
    return runs


def analyze(record):
    files = {ext: fetch(record, ext) for ext in EXTENSIONS}
    events = csv.DictReader(io.StringIO(files["events.tsv"].decode("utf-8-sig")), delimiter="\t")
    header = dict(line.split("=", 1) for line in files["eeg.vhdr"].decode("utf-8-sig").splitlines()
                  if "=" in line and not line.startswith(";"))
    info = json.loads(files["eeg.json"], parse_float=Decimal)
    rate = Decimal(1_000_000) / Decimal(header["SamplingInterval"])
    if rate != info["SamplingFrequency"] or rate != 1000:
        raise ValueError(f"{record}: unexpected sampling rate {rate}")
    if header["MarkerFile"] != record.rsplit("/", 1)[-1] + "_eeg.vmrk":
        raise ValueError(f"{record}: marker file does not match the header")
    duration = Decimal(info["RecordingDuration"])
    runs = trigger_runs(files["eeg.vmrk"].decode("utf-8-sig"))
    rows = []
    for i, (event, run) in enumerate(itertools.zip_longest(events, runs), 1):
        if event is None or run is None:
            raise ValueError(f"{record}: event and trigger counts differ at row {i}")
        start, end, code = run
        onset = Decimal(event["onset"])
        scaled = onset / 1000
        rows.append(dict(
            record=record, tsv_data_row_1based=i, onset=onset, recording_seconds=duration,
            marker_start_1based=start, marker_end_1based=end, trigger=code,
            in_bounds_seconds=int(0 <= onset < duration),
            in_bounds_scaled=int(0 <= scaled < duration),
            matches_start=int(scaled * rate == start - 1),
        ))
    return rows, sum(map(len, files.values()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("ds003420-check.tsv"))
    output = parser.parse_args().output
    records = [f"sub-{p}/ses-{s}/eeg/sub-{p}_ses-{s}_run-{r}"
               for p, s, r in itertools.product(("01", "02"), ("naming", "spelling"), (1, 2))]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(analyze, records))
    rows = [row for batch, _ in results for row in batch]
    payload = sum(size for _, size in results)
    n = len(rows)
    if not n:
        raise ValueError("No events found")
    counts = [sum(row[key] for row in rows)
              for key in ("in_bounds_seconds", "in_bounds_scaled", "matches_start")]
    with tempfile.NamedTemporaryFile("w", dir=output.parent, encoding="utf-8",
                                     newline="", delete=False) as tmp:
        tmp_path = Path(tmp.name)
        try:
            writer = csv.DictWriter(tmp, fieldnames=rows[0], delimiter="\t", lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        except BaseException:
            tmp.close()
            tmp_path.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp_path, output)
    finally:
        tmp_path.unlink(missing_ok=True)
    print(f"{len(records)} recordings | {payload:,} download bytes | {output}")
    print(f"Seconds within recording: {counts[0]}/{n}")
    print(f"Divided by 1,000 within recording: {counts[1]}/{n}")
    print(f"Exact trigger-run starts after scaling: {counts[2]}/{n}")
    print("At 1,000 Hz, milliseconds and zero-based sample indices are indistinguishable.")
    return 0 if (n, *counts) == (592, 0, 592, 592) else 1


if __name__ == "__main__":
    raise SystemExit(main())
