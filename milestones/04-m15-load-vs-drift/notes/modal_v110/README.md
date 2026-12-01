# M15 v1.10 launch and resume

Read PROGRESS.md/state.json/modal_calls.json before resuming. Calls are deployed and spawned detached, never foreground remote. All project access uses wsl -e bash -lc. No confirmation dataset bytes are downloaded to host.

Resume: python control.py run --work <Windows dispatcher work> --project <WSL M> --wsl-work <WSL dispatcher work>. A hard stop must be reviewed by Docker Claude; ordinary wait handoff resumes without duplicate submissions.

M15_FROZEN_BUNDLE points to the verified staging bundle; M15_FROZEN_MANIFEST_SHA256 pins the manifest itself. M15_CODE_ROOT, M15_VOLUME_ROOT, M15_LAUNCH_ROOT are image runtime roots.

New Volume m15-ds003523-v110; new application m15-v110-<run-id>. Recognize all four formal result states including unreadable. Retain raw stderr per attempt; at most3 system attempts per session. Unexpected-channel JobError stops immediately.

Result transport reads bytes and SHA256 only. safe_meta skips unapproved values without JSON decoding. First-round directories remain read-only; before/after baseline checks cover all221 existing files. Only after165 outputs and1320 manifest identities are locally verified may cleanup stop deployment and delete Volume. Modal retains historical stopped app records.
