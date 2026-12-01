# Changes from read-only modal/ launch layer

- app.py: unique m15-v110-<run-id> app and m15-ds003523-v110 Volume; Python 3.12.15 and exact copied requirements; same CPU1/2048MiB analysis and CPU1/1024MiB download.
- Check all 26 frozen files and separately pin FROZEN_v1.10 manifest SHA256 during image build and every cloud call. Bundle includes every registered file; no frozen code edits.
- Recognize unreadable as final alongside done/excluded/failed. Per-attempt audit/stderr persisted before Volume commit. Fatal channel-set signal returned without retry. Internal3300s watchdog leaves time to commit before3600s platform timeout.
- control.py rewritten for new output paths and attempt exit_code, fatal-stop policy, query transport handling, exact round spacing>=600s; each spawn immediately fsyncs journals and syncs to WSL before next spawn.
- bridge.py writes only modal_v110/ and formal_v110/ds003523/; verifies old modal/ and formal/ baseline, all frozen files and per-output remote SHA256; first-round admission hash manifest is read-only.
- safe_meta.py and requirements-runner.txt copied byte-identically. New check_frozen.py/policy.py centralize checks; tests use synthetic bytes only. No local confirmation EEG downloads.
- Initial inline shell inspection hit quoting SyntaxError; fixed using parameterized scripts under dispatcher work root. No frozen code execution or dataset download occurred locally.

- Before first cloud query, controller round gate refined to wait until the last newly submitted call is600s old, avoiding an extra query round for a partially aged submission batch. Local controller restarted from persisted55-call journal; cloud download calls were left running.

- Billing display distinguishes an absent application entry from a reported zero charge. Final billing snapshots are refreshed after cleanup; missing entries are reported as not yet available.
