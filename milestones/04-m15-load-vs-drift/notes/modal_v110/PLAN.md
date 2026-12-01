# M15 v1.10 launch execution plan

Goal: rerun all 165 ds003523 confirmation sessions with the frozen v1.10 code, isolated resources and blinded output transport.
Architecture: reuse first launch layer, patch only new modal_v110 files; Windows controller deploys and spawns detached calls, WSL bridge handles project writes.
Constraints: no edits to 26 frozen files, modal/ or formal/; no score decoding or aggregation; no local dataset downloads; cost ceiling USD20.

- [x] Verify all 26 hashes and snapshot protected directories; record initial billing.
- [ ] Build byte-identical frozen bundle; adapt launcher to new app/Volume and unreadable, raw attempt stderr, fatal channel signal.
- [ ] Synthetic launch tests: frozen rejection, all four final states, no-file retry limit, fatal stop, exact input identities and transfer hashes.
- [ ] Deploy Python3.12.15 identical requirements, CPU1/2GiB analysis/network blocked/single BLAS thread.
- [ ] Spawn and durably journal each call; poll no faster than 600s; check monthly billing each round.
- [ ] Retrieve outputs byte-for-byte, verify remote hashes, merge 1320 input hashes and compare first round.
- [ ] Verify protected baseline and frozen hashes, then stop app/delete Volume only after complete local transfer.
- [ ] Write engineering report and receipt; hand off if cloud wait exceeds one hour.

Review focus: unreadable is final; exact channel-set JobError stops new submission without retry; attempt limit3; missing/partial transfers retain Volume; score parser skips values without decoding.
