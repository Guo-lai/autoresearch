# Milestones

[Back to project home](../README.md) · [简体中文](README.zh-CN.md)

Manuscripts, advance predictions, reviews and analysis code for four results. The agents proposed and ran each study; a model from another vendor reviewed or independently replicated it. All datasets are public; no raw data or run logs are included here. Notes are mostly in Chinese; the Hinss2021 manuscript is in English.

| # | Study | Dates | Result | Status |
|---|---|---|---|---|
| 01 | [Hinss2021: cross-session alignment from rest only](01-hinss2021/) | Oct 24–Nov 2 | Band-wise rest re-centering beat broadband re-centering by 2.6 points of balanced accuracy (5 of 6 participants, one-sided p=0.011) and by 5.7 points under the muscle-reduced control (6/6, p=0.004), meeting the pre-registered positive criterion. The first gain is below the pre-registered smallest effect of interest, and the transductive reference still leads. | Third-round draft; **see the later finding below** |
| 02 | [M11: motor imagery, shuffled vs blocked cross-validation](02-m11-mi-shuffle-vs-block/) | Nov 7–11 | Lee2019, 50 participants: CSP+LDA AUC difference Δ=−0.0010, 90% interval [−0.008, +0.006], inside the ±0.02 equivalence bounds; TS+LR Δ=−0.0093. The predicted AUC inflation (CSP+LDA +0.01 to +0.04, TS+LR +0.02 to +0.06) did not appear. | Internal results page |
| 03 | [M13: P300, split by flash vs by character](03-m13-p300-split/) | Nov 7–11 | Random per-flash splits exceed character-grouped splits by only 0.001–0.004 (P1 +0.0011 [+0.0001, +0.0021]; P2 +0.0038 [+0.0023, +0.0056]), judged negligible. The forecast of 0.01–0.05 inflation in single-flash AUC pooled across five datasets missed (BI2013a alone, pipeline 2: +0.0118). | Internal short note, not submitted |
| 04 | [M15: inflation when workload is tied to time](04-m15-load-vs-drift/) | Nov 7–11 | The same trials arranged two ways: simulated blocks with workload tied to time, and workload balanced within each time segment. Under shuffled cross-validation the former scores higher AUC by 0.092 (ds003523, [0.075, 0.110]) and 0.111 (ds004117, [0.041, 0.181]), both above the 0.03 threshold. Holding out whole time-segment pairs, the per-dataset estimates are −0.021 and +0.019, direction uncertain. | Internal short note, not submitted |

## Contents

- **01-hinss2021**:
  - `paper/`: the third-round draft (tex, pdf, figures); `paper-attempt1.pdf`: the first draft;
  - `reviews/`: four rounds of cross-vendor review;
  - `predictions/`: the three models' prediction sheets and the muscle criterion, sealed before the held-out evaluation, plus the reconciliation afterwards; `sha256sum -c` against the included checksums shows the files are unchanged;
  - `evaluator/`: the evaluator, task contract and enforcement tests.
- **02–04**: `notes/` holds preregistrations, results pages, short notes and reviews; `code/` holds the analysis code. M13 and M15 also have `replication/`: code written independently by another vendor's model, with the comparison report.

## Later finding (Hinss2021)

The manuscript describes the calibration segment as pre-task rest. A later check of the raw recordings showed it was recorded at the end of the session. The sealed score stands, but the claim about calibrating from rest before a new session had to be narrowed. The third-round draft was not revised accordingly; see [paper/ERRATUM.md](01-hinss2021/paper/ERRATUM.md), which also explains how to build the paper without the template style files (not included because their redistribution terms are unclear).

## Notes

- Absolute local paths in the code were replaced with placeholders such as `<DATA_DIR>` and `<PROJECT_ROOT>`, so some content hashes no longer match the frozen manifests (MANIFEST / FROZEN) inside the studies.
- Logs and intermediate result JSON referenced by the results pages are not included.
- Cloud compute app IDs, call IDs, internal run IDs and conversation IDs were replaced with placeholders, except in `01-hinss2021/predictions/`, where conversation IDs are kept so that `sha256sum -c` still verifies the sealed files.
- Short quotations from third-party papers in the notes come from the cited CC BY 4.0 open-access papers.
- Terms such as "VPS judge", "container Codex" and "ar-runner" in the notes are internal role names of the system at the time.
