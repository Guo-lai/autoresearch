#!/usr/bin/env bash
# Prepared for the follow-up dispatch. Never started in phase 1.
set -euo pipefail
: "${M15_REPO:?repository root required}"
: "${M15_DATA_PARENT:?dataset parent required}"
: "${M15_OUT:?output root required}"
: "${M15_MANIFEST:?metadata manifest required}"
: "${M15_PYTHON:?interpreter required}"
: "${PYTHONPATH:?PYTHONPATH required}"
: "${TMPDIR:?authorized temporary directory required}"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
cd "$M15_REPO" || exit 9
args=(--manifest "$M15_MANIFEST" --data-parent "$M15_DATA_PARENT" --output-root "$M15_OUT" --authorize-real-eeg)
if [[ -n "${M15_REFERENCE_WIDTHS:-}" ]]; then args+=(--reference-widths "$M15_REFERENCE_WIDTHS"); fi
exec "$M15_PYTHON" replications/m15-codex/run_stage2.py "${args[@]}"
