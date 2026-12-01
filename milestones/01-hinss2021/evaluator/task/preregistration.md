# Preregistration: Hinss2021 online session alignment

Written 2026-10-21 (UTC), before any v3 search on this task. `evaluate.py` and `evaluate_final.py` are
byte-identical and compute everything below; this file, `task.md`, both evaluators and every resource file
are hashed in `task_contract.json` before the search starts.

## Question
Using only the new session's 1-minute eyes-open rest recorded before its task blocks, can a method beat
resting-state re-centering for cross-session 3-class workload decoding, in both the main condition and EMG
control 2?

## Data and split
- Hinss2021, Zenodo 5055046 v2, sessions S1 and S2 (S3 has no labels and is not used), 15 subjects.
- Split drawn 2026-10-21T04:51:35Z, before any accuracy on P05-P15 was computed:
  `np.random.default_rng(20261021).choice(np.arange(5, 16), size=6, replace=False)`, numpy 2.4.6.
  Final (sealed): P05 P06 P08 P09 P11 P15. Search: P01 P02 P03 P04 P07 P10 P12 P13 P14.
  Record `results/split_20261021.json`, sha256 b3c0cbcdcdb2322cc949d6bad76513c5a5f9290b9de41635a6c49d170138abbf.
- P01-P04 were analysed in step 1 and all nine search subjects in step 1.5 (plain .40, rs_recenter .44,
  transductive .505 / .545 at 0.5 s / 2 s). For the sealed subjects only loader and data checks were looked at.
- Each evaluator reads only its own plane and checks content disjointness at startup (file and epoch hashes).

## Endpoint
- Per episode: balanced accuracy over all test-session task windows (447 windows of 2 s or 1788 of 0.5 s).
- Per subject s and condition c: score_c(s) = mean over 2 directions x 2 windows.
- Contrast: delta_c(s) = score_c(candidate) - score_c(rs_recenter), for c in {main, ctrl2}.
- The candidate on the sealed plane is the single program promoted by the v3 search (highest combined_score).

## Test, thresholds and outcomes
- For each c: one-sided paired t-test of delta_c over the 6 sealed subjects, H1 mean > 0, alpha 0.05, and the
  one-sided upper bound U_c = mean + t(0.975, 5) * sd / sqrt(6) (97.5% each, so the pair is simultaneous at 95%).
- Smallest effect of interest SESOI = 0.04 (the size of the rs_recenter-over-plain gain in step 1.5).
- Both gating conditions must pass (intersection-union; no multiplicity correction for the joint claim).
- Outcomes, decided in this order:
  1. invalid (code 0): the sealed evaluation is incorrect (protocol violation, online-consistency failure, crash
     or timeout), or the pre-run audit finds embedded cross-subject statistics, seed/subject lookups or
     accumulation on test windows. A harness discard caused by the candidate (crash, timeout or exhausted budget
     before the declared reset sequence completed) is also invalid, not an infrastructure failure. Who caused a
     discard is decided from the evidence (candidate exit status and diagnostics, broker and evaluator logs), not
     from the error class the harness assigns: a candidate process that exits or is killed, with any exit code
     (125-127 included), caused it. A sealed evaluation that started (invocation recorded) but left no final
     manifest is invalid unless that evidence shows an infrastructure fault before the first candidate call.
     This is a pipeline failure, not a scientific result.
  2. positive (code 3): p_main < 0.05 and p_ctrl2 < 0.05. This shows an improvement above 0 in both conditions,
     not one of at least 0.04.
  3. negative (code 1): not positive, and U_main < 0.04 or U_ctrl2 < 0.04. This excludes, at 95%, that the
     improvement reaches 0.04 in both conditions.
  4. inconclusive (code 2): otherwise.
- Degenerate spread: any zero-variance delta_c gets p = 1 and U = 1 (no inference, so that condition supports
  neither positive nor negative). This includes every delta_c exactly 0, which is reported descriptively as
  "identical to rs_recenter on these subjects"; equal sample scores do not make the population difference 0.
- The t-test assumes roughly normal differences at n = 6; the sign-flip test (all 64 sign assignments, exact under
  the null that each difference is symmetric about 0) is the reported sensitivity analysis and has no decision role.
- Negative and inconclusive are legitimate preregistered results of this round.

## Windows and EMG controls
- 0.5 s and 2 s are averaged into the endpoint; neither must pass on its own. Per-window deltas with the same
  statistics are secondary.
- Control 2 (FT7 FT8 FT9 FT10 T7 T8 TP7 TP8 removed, every window low-passed at 25 Hz on its own) gates the claim.
  The 8th-order Butterworth attenuates content above 25 Hz strongly but does not remove it; the claim is limited to
  this operational definition.
- Control 1 (25-40 Hz log power of the same 8 channels, aligned like each built-in line) is reported only and has
  no veto. For the candidate the comparator is the RS-aligned proxy, since the candidate's information equals the
  rs_recenter line's.

## Online constraint
- Test windows are sent one per call in an order drawn from fresh operating-system entropy; each episode runs in two
  fresh containers with two independent orders, and for every window the predicted class must be identical and the
  probabilities must agree within 1e-6. Failing this makes the evaluation incorrect. The check catches order
  dependence that changes a class or moves a probability by more than 1e-6; it cannot prove that no state is kept,
  so the pre-seal audit also looks for accumulation on test windows.
- Content checks exclude exact duplicates of whole 2 s epochs and files; transformed or partially overlapping copies
  rest on provenance (md5-verified Zenodo zips, one folder per participant).
- Before the sealed run, the promoted program's source is read for embedded cross-subject statistics and for
  branches on seed or subject identity (task.md rule); a finding makes the outcome invalid.
- Preprocessing never uses labels or presentation order: control 2 and control 1 filter each window on its own.
  Step 1.5 filtered contiguous blocks grouped by label, so control 2 numbers may differ slightly from step 1.5.

## Secondary results (descriptive)
- Exact one-sided sign-flip p (handles ties and zeros) and the number of improved subjects for each delta_c.
- Per-window and per-direction results; plain and transductive lines; share of the rs_recenter-to-transductive gap
  closed; block-level label-permutation rank (6 assignments) per episode and line.

## Power (informational)
- Search-group dispersion of window-averaged differences: rs_recenter - plain SD 0.080 (main), 0.039 (ctrl2);
  transductive - rs_recenter SD 0.084 (main), 0.060 (ctrl2).
- One-sided t, n = 6, alpha 0.05: +0.04 gives power 0.28 / 0.41 / 0.52 at SD 0.08 / 0.06 / 0.05; +0.10 gives
  0.83 / 0.97 / 0.99. With the correlation between conditions unknown, the chance of "positive" lies between
  max(0, p_main + p_ctrl2 - 1) and min(p_main, p_ctrl2): with SD 0.08 (main) and 0.06 (ctrl2) about 0-0.28 at
  +0.04 and 0.80-0.83 at +0.10.
  Coordinator reference (two-sided paired t, n = 6): 0.17 at +4 points, 0.59 at +10 points. A true gain of 3-5
  points will most likely end inconclusive.

## Changes
- Any change to this rule, the endpoint, the evaluator or the resources after the search starts is a deviation
  and must be reported as such.
- The sealed plane is evaluated once. A rerun is allowed only after an infrastructure failure, as defined under
  invalid above, that produced no metrics; the first metrics produced are the result. A rerun is never
  automatic: a person decides it from the evidence, and it is reported together with the failed attempt.
