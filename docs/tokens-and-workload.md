# Tokens, compute and workload

[Back to project home](../README.md) · [简体中文](tokens-and-workload.zh-CN.md)

Period: 19 October to 21 November 2026, 12:15, about five weeks. Figures come from the session logs kept on each machine, deduplicated by session, response ID and message ID, counting only records attributable to this project. Logs have gaps, so **counts and daily rates are lower bounds**; shares and ratios are estimates from the available records, and missing records could move them either way.

## Totals

| Item | Amount |
|---|---:|
| Tokens including cache | 8.39 billion |
| of which cache reads | 8.02 billion (95.5%) |
| New input + output | 337 million |
| of which output | 58.4 million |

Almost all tokens are cache reads: at every step an agent re-reads rules, state and materials, and that content hits the cache. New input and output are only about 4%. Models were used mainly through subscriptions with three vendors.

## By phase

| Phase | Dates | Output | Incl. cache | New input + output | Model share (incl. cache) |
|---|---|---|---:|---:|---|
| 1 Base and pilot | Oct 19–23 | Evaluator accepted; a four-participant pilot changed the question the formal study asked | 219 M | 3.25 M | Claude |
| 2 First sealed study | Oct 24–30 | Hinss2021: six search rounds, one sealed evaluation, first manuscript draft | 110 M | 0.88 M | Claude |
| 3 From scoring code to auditing claims | Oct 31–Nov 6 | Rest-timing recheck and narrowed claim; manuscript revisions; turn to evidence audits | 807 M | 30.8 M | Gemini 39%, Claude 36%, Codex 25% |
| 4 Formal audits | Nov 7–11 | Formal studies M11, M13, M15 with independent replications | 725 M | 27.0 M | Gemini 36%, Claude 33%, Codex 30% |
| 5 Migration and autonomous question choice | Nov 12–19 | Moved to the cloud; 146–149 questions screened, zero new formal studies | 2.85 B | 104 M | Codex (91%) |
| 6 Revised screening | Nov 20–21 noon | Duplicate index, predictions before promotion, interruption reconciliation | 3.68 B | 172 M | Codex (97%) |

Per day (new input + output): about 5.4 M in phase 4, 13 M in phase 5 and 114 M in phase 6.

## Compute

| Resource | Scale | Use |
|---|---|---|
| Linux cloud server | Entry-level, CPU only | Resident engine, coordinator, watch, metadata checks |
| Local workstation | One consumer GPU | Reading real waveforms, training, evaluation |
| Cloud compute | Pay per use, with a spending cap | Jobs beyond one machine |

The formal studies decode and cross-validate public EEG data with the compute listed above.

## Reading

- **Phases 1–4** used 22% of the cache-inclusive total (18% of new input plus output) and produced a manuscript draft and three formal studies with independent replications.
- **Phases 5–6** used 78% (82% of new input plus output), mostly on large-scale screening and coordination, and opened zero new formal studies in that time. Phase 6 ran at more than 20 times the intensity of phase 4.
- As spending rose, the model mix shifted from three vendors to mostly Codex, which carried the high-concurrency coordination and screening.
- Early coverage is incomplete and phases 1–4 may be undercounted, so tokens per result cannot be compared reliably across phases. The 21 November review judged that late-phase intensity exceeded what the research return could support; the next day new research was narrowed to a single line.

## Workload (12–25 November)

2,131 tickets, 2,038 completed, 313 of them cross-vendor reviews; 163 hourly rounds, 711 paper screens, 93 provenance audits of published datasets.
