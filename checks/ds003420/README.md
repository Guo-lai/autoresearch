# Recompute the ds003420 timing check

From the repository root, run the following command using Python 3.9+ and its standard library.

```sh
python checks/ds003420/check.py
```

The script reads **eight recordings** in the fixed [OpenNeuro v1.0.2 snapshot](https://openneuro.org/datasets/ds003420/versions/1.0.2). The sample consists of participants 01 and 02, naming and spelling sessions, and runs 1 and 2 in each. The result describes those eight recordings.

Each recording contributes four files (32 total). The events table supplies the original onsets. The BrainVision header provides the sampling interval and marker filename. The EEG JSON sidecar supplies the recording duration and a second sampling-rate check. The BrainVision marker file lists hardware triggers at one-based sample positions. The 32 response bodies total **55,444,170 bytes** (55.44 MB, 52.88 MiB). No voltage time series is needed. The snapshot declares CC0. [Dataset metadata](https://github.com/OpenNeuroDatasets/ds003420/blob/1.0.2/dataset_description.json)

The two bounds checks count events in the half-open interval from zero up to the recording duration, first using the onset as seconds, then dividing it by 1,000. Independently, the script groups successive samples carrying the same D249 or D250 trigger into a run. Within each recording, it pairs event rows and marker runs in order and checks for equal counts. A row matches when its rescaled onset times the sampling rate equals the first marker sample minus one. This tests timing alignment. It does not infer a trigger's behavioral meaning.

| Reading | Result |
|---|---:|
| As seconds, onset inside the recording | 0/592 |
| After division by 1,000, onset inside the recording | 592/592 |
| Exact match to the start of the corresponding trigger run | 592/592 |

At 1,000 Hz, a millisecond is exactly one sample interval. Both candidate units produce the same times. The published files used here cannot settle which unit was intended. [BIDS onset definition](https://bids-specification.readthedocs.io/en/stable/modality-agnostic-files/events.html)

The output is `ds003420-check.tsv` in the current directory. Use `--output PATH` for a different destination. It contains recording and event identifiers, the original onset, recording duration, marker run bounds, trigger code, and the three row-level checks (1 for true, 0 for false). A verified run exits with status 0.
