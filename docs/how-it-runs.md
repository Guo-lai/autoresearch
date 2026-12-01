# How autoresearch runs

[Back to project home](../README.md) · [简体中文](how-it-runs.zh-CN.md) · [Architecture and iterations](architecture.md)

As of late November 2026. Code skeletons are in [system/](../system/README.md).

## Deployment

```mermaid
flowchart LR
  subgraph cloud["Linux cloud server (always on, CPU only)"]
    engine["Hourly engine<br/>research lead"]
    lane["Resident coordinator<br/>dispatch, reconcile, schedule reviews"]
    judge["15-minute watch<br/>heartbeat, silence alert, second opinion"]
  end
  subgraph board["Project board"]
    pause["Pause switch, current decisions, receipts"]
    queue["Compute task queue"]
  end
  subgraph home["Local workstation (consumer GPU)"]
    worker["Compute worker"]
  end
  rent["Rented cloud compute"]
  person["Maintainer"]

  person -->|goals, authorization, pause| pause
  pause --> engine
  engine -->|observation to test this round| lane
  lane -->|tickets| queue
  worker -->|pulls| queue
  worker -->|receipts| queue
  lane -.->|large jobs| rent
  judge -->|engine-silence alert| pause
  lane -->|milestones, pending decisions| person
```

- **Agents live on a Linux cloud server**: online around the clock, every vendor's command-line agent runs unattended, and scheduled jobs and resident processes are managed by the system. The server has no GPU and only judges, dispatches and reviews.
- **Computation runs on a local GPU workstation**; jobs beyond one machine go to rented cloud compute.
- **The cloud cannot log in to the workstation**: tickets go into the board's queue, the worker on the workstation pulls them and posts receipts, and it runs only locally allowed entry points. When the workstation is offline the cloud continues with work that needs no compute and does not resend jobs.
- **Execution and review use different vendors' models**: the session that executed a ticket cannot approve it.

## Choosing questions

Ideas come from three sources:

- documentation of public EEG datasets (OpenNeuro, MOABB and others): acquisition notes, event markers and published uses;
- weak points in published claims, for example how the test set was split, or whether time drift or eye movement could explain a reported accuracy;
- open objections left by earlier studies.

Since 21 November new questions pass a shared duplicate index, so the same question cannot return under a new name. The selection criterion is the **ceiling of the result**: if the idea is entirely right, which published claim or which BCI analysis decision changes? A small gain on one dataset, a model swap or an extra control does not qualify.

The scale-up week covered 146–149 questions; 90 directions remained on 1 December. From 22 November new research was narrowed to one line (auditory-imagery EEG) and broad screening paused.

## Three tiers

| Tier | Content | Resources |
|---|---|---|
| Paper screen | Check direct precedents, then verify against the original data documentation that the key observation exists. Metadata only. | Almost none |
| Small-sample development | At most a day on the data, comparing the target signal with muscle, eye-movement and time-drift confounds. | Small |
| Formal study | Pre-registered; confirmatory results seen only after freezing. At most two at once. | Full compute and independent review |

Before a promotion, four items are written down: the budget cap for the tier, why it is worth it, the predicted result, and which result would mean the judgement was wrong. No promotion without the last. Within the authorization, choosing, promoting, adding investment and closing are the agents' decisions. The scale-up week opened zero new formal studies.

## When a result counts

- **Freeze, then score.** Plan, code and decision rules are fixed before confirmatory results; held-out test data is scored once, after the algorithm is locked.
- **Changing a criterion after seeing data** is allowed only for reversible, scientifically justified adjustments. Another vendor's model rules on it independently, the result under the original criterion is still reported, and the change is logged as a deviation and pinned to the top of the next briefing.
- **Two independent reviews.** Freezing, promotion, first real scoring and major conclusions each need review by models from two vendors.
- **Failed first runs are kept.** After a fix the study is re-frozen and rerun, and both runs stay on record. An engineering error is never a reason to exclude participants.
- **Tool check.** The data-checking tool is tested on deliberately corrupted data with clean controls: 34 of 37 runs scored full marks. Limitation: the generator and the agent under test share a system user, so answer isolation is limited.
- **Judgement replay.** Nineteen real past decisions, rolled back to the material visible at the time; reference answers locked first, then blind grading: error prevention 6/6, question choice 4/5, false alarms on clean control items 0/4. Release rule fixed in advance: below 60% on error prevention or question choice, or above 30% false alarms, fix the system first; at least 75% on both with acceptable false alarms before real questions are released. This is a retrospective process trial and does not show that scientific judgement improves.

## Hourly engine

A system timer starts it at :10 every hour; each round has a time limit and only one runs at a time.

Before a round, an outer program checks four things; if any fails, no new research starts:

1. whether the board's pause switch is on or a decision is waiting for the maintainer;
2. whether the official 5-hour and weekly quota windows are both below the stop line (unreadable counts as failing). The stop line sits in configuration the models cannot edit; near the line, quota is rechecked before every dispatch;
3. authorization: new research explicitly permitted, and research scope, permitted data and protected rule files readable;
4. task ledger and research state readable.

Inside the round:

1. check that the coordinator, workers and queue are healthy;
2. read rules, goals, the last handover and the current decisions;
3. reconcile: old tickets in an unknown state are checked by original ID against artefacts and receipts; anything unconfirmed is marked "unknown" and not resent because a session dropped;
4. decide which observation deserves the next unit of compute, stating which published claim it affects, what two rival explanations predict for it, and whether real data can separate them;
5. close out: predictions, measurements, gaps and next steps go into the project record; briefings are updated at fixed times. Empty rounds are recorded as empty.

## Coordination and watch

- **Resident coordinator**: every 30 seconds it fills free worker slots, with at most two heavy jobs at once, after checking the pause switch, quota and global concurrency. Coordinator rounds wake on events: a worker returns, local compute finishes, a registered file or time arrives, pending rulings or current decisions change, a pause is lifted, quota is restored. Rounds are at least 15 minutes apart, with a fallback run once 3 hours have passed. If the coordinator does not acknowledge within 3 minutes, the channel locks until a person clears it or switches to the other vendor.
- **15-minute watch**: writes a heartbeat. If the engine has not updated the board for several hours, it pins an alert to the top of the maintainer's daily list and removes it on recovery. When research status changes, it asks another vendor's model, with all tools disabled, for a second opinion.

## Human control

- **Hard constraints**: a section of the goal file that the agents' self-iteration may not edit, such as sealed data that must never be touched and the quota stop line. Quota and authorization settings live in a system directory the agents cannot write.
- **Pause switch**: while on, each round writes one log line and exits. Used once, on 25 November.
- **Current decisions**: conclusions from the maintainer's conversation with the coordinator, numbered and versioned. The engine and coordinator read them at the start of every round and record the version in receipts.
- **Directives by receipt**: changes of direction issued through the board, such as the narrowing to one line on 22 November; tickets in flight are still reconciled under their original ID and input version.
- **Briefings**: five fixed times a day, updated only when there is news. Milestones on top: promotion to a formal study, freezing, unblinding, closing, changes to engine behaviour.
- **Waits for the maintainer**: new spending, new permissions, logins and accounts, publishing in the maintainer's name, using the lab, irreversible actions.

## Resources

| Resource | Scale | Use |
|---|---|---|
| Linux cloud server | Entry-level, CPU only | Hourly engine, coordinator, watch, metadata checks, small synthetic experiments |
| Local workstation | One consumer GPU | Reading real waveforms, training, evaluation |
| Cloud compute | Pay per use, with a spending cap | Jobs beyond one machine, after a cost comparison |
| Project board | Small server | Pause switch, current decisions, receipts, task queue |
| Models | Subscriptions with three vendors | OpenAI Codex: hourly research lead, resident coordinator; Claude: independent review, interactive coordination; Gemini: long literature reading |

In October the engine ran on the local workstation; it moved to the cloud server in mid-November.

## Design points

- continuity through files, not model memory: goals, current decisions, task ledger and research state stored separately;
- separate ledgers for "was it delivered" and "which scientific claim did it change";
- the observation that would change your mind is written down before promotion;
- execution and review by different vendors;
- unknown state is marked unknown, not resent.
