# Goal
- Cross-session decoding of mental workload (MATB easy / medium / difficult, 3 classes) from EEG, Hinss2021 (Zenodo 5055046, CC-BY-SA-4.0): 2 s epochs, 61 channels, 250 Hz, released preprocessing (1-40 Hz, average reference, SOBI + ICLabel).
- Online session alignment: a decoder trained on one session meets a new session of the same person. The only data from the new session it may use for calibration is the 1-minute eyes-open resting state recorded before that session's task blocks.
- Find a method that beats resting-state re-centering (`program_0`) in both the main condition and EMG control 2, with 0.5 s and 2 s windows.

# Episodes
One episode = (subject, direction S1->S2 or S2->S1, condition, window). Conditions:
- `main`: the released 61-channel data.
- `ctrl2` (EMG control 2): the evaluator removes FT7 FT8 FT9 FT10 T7 T8 TP7 TP8 and low-passes every window on its own at 25 Hz (zero-phase 8th-order Butterworth). You receive only the 53-channel filtered windows.

Windows are consecutive non-overlapping crops of the 2 s epochs (0.5 s = 125 samples, 2 s = 500 samples), float32 microvolts.

# Candidate interface (`python_rpc_v1:handle`)
`program_0/src/program.py` defines `handle(request) -> response`. Per episode the evaluator sends:
1. `{"op": "reset", "seed": s}` -> `{"ok": true}`. Each reset starts a fresh process in a fresh container; nothing survives it.
2. `{"op": "load", "name", "dtype", "shape", "part", "n_parts", "data"}` -> `{"ok": true}`, repeated until each array is complete (`data` is base64 of little-endian C-order bytes, parts in order). Arrays:
   - `train_x` (n, C, T) float32: task windows of the training session, easy block then medium then difficult, recording order within each block;
   - `train_y` (n,) int8: 0 easy, 1 medium, 2 difficult;
   - `train_rest` (m, C, T) float32: resting-state windows of the training session;
   - `test_rest` (m, C, T) float32: resting-state windows of the test session.
3. `{"op": "fit", "meta": {"sfreq", "window_s", "condition", "channels", "classes", "seed"}}` -> `{"ok": true}`.
4. `{"op": "predict", "shape": [C, T], "x": base64 float32}` -> `{"proba": [p_easy, p_medium, p_difficult]}`, once per test-session task window. The class with the largest probability is the prediction.

Time limits per operation: load 120 s, fit 900 s, predict 60 s; resets are bounded by the harness. CPU only, no network, read-only file system except `/tmp`, only the packages in `requirements.txt`. Your container shares the machine with the evaluator, which computes its built-in lines at the same time: pin BLAS to one thread before importing numpy, as `program_0` does; with the default thread count `fit` ran over 100 times slower in testing and timed out.

Whole-evaluation time budget (this is what failed most often): all episodes of one evaluation share a single wall clock of 3600 s, of which 120 s are reserved for finishing, so about 3480 s are left for the candidate. The search plane has 72 episodes (9 subjects x 2 directions x 2 conditions x 2 window lengths) and every episode runs twice (reset, load, fit and all predicts, once per order). That is on average about 48 s per episode for both runs together; aim for at most 40 s. Reference: `program_0` took 18.9 s per episode on average in the 2026-10-30 smoke test (25.9 s with 0.5 s windows, 11.9 s with 2 s windows; 1361 s for all 72), so a method may cost roughly twice `program_0`, not more. Episodes run in a fixed order (subject, direction, condition, window), so a method that is too slow fails on the last subjects. When the budget runs out the remaining episodes get no candidate result and the whole evaluation is incorrect. The final plane has 48 episodes under the same budget. Why and at which episode a candidate failed is recorded in `evaluation_evidence.json`: `solution.evaluator` of the first episode (also total candidate seconds and episodes completed) and `solution.candidate_failure` of every episode without a candidate result.

# Rules (enforced by the evaluator)
- Test-session task windows arrive one per `predict` call, in an order drawn from fresh operating-system entropy at run time, with no index, block, label or time information. You never receive them as a batch.
- Every episode is run twice, in two fresh containers, with two independent orders. For every window the two predicted classes must be identical and the probabilities must agree within 1e-6, otherwise the evaluation is incorrect. Predictions must therefore be a deterministic function of the episode's loaded data and the window itself. Accumulating or adapting on test windows across calls is forbidden: whenever it changes a class or moves a probability by more than 1e-6 between the two orders the check fails, and the promoted program's source is audited for it. The class check is exact, so keep the numerics reproducible: fix every `random_state`.
- Malformed responses, timeouts and crashes make the evaluation incorrect.

# Rules (not enforceable, still binding)
- Use only the data loaded in the current episode. Do not embed parameters, statistics, templates or models estimated from any other subject or session, and do not branch on `seed` or subject identity; cross-subject transfer is out of scope. The promoted program's source is audited for this before the sealed run.
- No test-session task data in any form, no online or cumulative adaptation, no session S3, no deep networks.

# Scoring
- Balanced accuracy over the test windows of each episode; per subject and condition, the mean over 2 directions x 2 windows.
- `delta_main`, `delta_ctrl2`: mean over subjects of (candidate - rs_recenter) in that condition.
- `combined_score = min(delta_main, delta_ctrl2)`; `program_0` scores 0. An incorrect evaluation scores -1, and candidate-derived metrics are -1.
- Reported alongside: the plain (no alignment), rs_recenter and transductive lines (the transductive line uses the unlabelled test-session task windows; it is an upper reference that candidates may not imitate), per-window values, EMG control 1 (25-40 Hz log power of the 8 temporal channels, aligned like each line), and block-level label-permutation ranks.
- The search plane uses 9 subjects. The sealed final plane runs the same evaluator code on 6 other subjects once; its verdict follows `preregistration.md`.
