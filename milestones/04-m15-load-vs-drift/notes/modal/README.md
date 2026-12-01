# M15 Modal launch layer

This directory contains launch code only. Never edit the files enumerated by the project's FROZEN.json. The controller never runs aggregate and never decodes score values from session JSON.

Parameters used by the Windows controller:

- `--work`: dispatcher-owned Windows staging directory.
- `--project`: WSL M project path.
- `--wsl-work`: WSL view of the same staging directory.

Read PROGRESS.md, state.json, modal_calls.json and attempts.tsv before resuming. Keep the same work directory and journal. An ordinary wait handoff can be resumed with `python control.py run --work <work> --project <M> --wsl-work <wsl-work>`. Do not resume a frozen-hash failure or a three-attempt formal failure without reading the error and referring it to Docker Claude. Billing at or above USD 20 remains a hard stop.

Deployment is `python -m modal deploy <work>/app.py` after setting M15_FROZEN_BUNDLE to a staging copy of FROZEN.json and exactly its enumerated files; requirements-runner.txt must be the complete runner pip freeze. preflight.py takes `<M> <wsl-work>` and builds that copy after checking every hash. Docker runner pip freeze was used because the WSL-visible venv interpreter symlink is valid inside ar-runner only. Preserve the requirements file for exact rebuilding.

The cloud image uses M15_CODE_ROOT and M15_VOLUME_ROOT. Downloads use OpenNeuro public S3 transport and must match every byte-size and frozen snapshot content ID (MD5E for .set/.fdt, git blob SHA-1 for other files). Thus S3 current contents cannot silently substitute a different snapshot. Original CRN HTTP 5xx errors are retained in state.json as launcher transport errors. Actual verification failures after two downloads remain data errors and never enter analysis.

Each session spawn is journaled immediately before submitting the next. Queries for each FunctionCall are at least 600 seconds apart, including across restarts. The analysis function commits both result and engineering audit to Volume. done/excluded/failed results with matching identity/fingerprint are reused.

retrieve() performs byte-for-byte downloads and WSL-side SHA-256 checks, verifies all 165 results and all 1320 unique manifest paths, then stops the application and deletes Volume. Missing results or a stopped controller never authorize Volume deletion. The Volume is m15-ds003523; the app is m1x-<run-id>.

Synthetic tests stay in the dispatcher work directory. They do not read or download confirmation data. Logs and requirements are engineering evidence; formal result files are transported without inspecting scores.
