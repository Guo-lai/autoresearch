# How autoresearch runs on its own

[Back to project home](../README.md) · [简体中文](how-it-runs.zh-CN.md) · [Architecture and design history](architecture.md)

This page is about the approach, not installation. The whole system is tied to my own accounts, machines and project board, so copying it would not work, and there is no need to. What is worth borrowing is this: **where ideas come from, how they are filtered step by step, when a result counts, what the system checks every hour, and where a person steps in.** It describes the setup as of late November 2026. All figures come from real run records, and simplified skeletons of the code are in [system/](../system/README.md).

## The whole picture

```mermaid
flowchart LR
  subgraph cloud["An always-on Linux cloud server (CPU only)"]
    engine["Hourly engine<br/>research lead"]
    lane["Resident coordinator<br/>dispatch, check results, schedule reviews"]
    judge["15-minute watch<br/>heartbeat, silence alert, independent check"]
  end
  subgraph board["Project board (a second small server)"]
    pause["Pause switch, current decisions, receipts"]
    queue["Compute task queue"]
  end
  subgraph home["Workstation at home (one consumer GPU)"]
    worker["Compute worker<br/>downloads public data, reads waveforms, trains"]
  end
  modal["Rented cloud compute, on demand"]
  person["Me"]

  person -->|goals, authorization, pause| pause
  pause --> engine
  engine -->|observation to test this round| lane
  lane -->|compute tasks| queue
  worker -->|pulls work| queue
  worker -->|run receipts| queue
  lane -.->|large jobs| modal
  judge -->|alert if the engine goes quiet| pause
  lane -->|milestones, decisions waiting for me| person
```

Why I set it up this way:

- **The agents live on a Linux cloud server.** Autonomous research needs someone on duty all the time: a round every hour, through the night, and someone to pick up finished work promptly. My home computer gets switched off and restarted, and I use it myself, so it is a poor place for a standing post. A Linux server is online around the clock, every vendor's command-line agent runs on it unattended, and scheduled jobs and resident processes can be handed to the operating system. When something breaks it can be restarted on its own without touching my own machine. The server is modest, CPU only, so it does the thinking, dispatching and reviewing.
- **Everyday compute stays at home, with rented capacity when that is not enough.** Computation on real EEG data mostly goes to the workstation with a GPU at home. Jobs too big for one machine go to rented cloud compute. Where a job goes depends on what it needs and what I have authorized.
- **The cloud cannot reach into my home machine, by design.** Each task the cloud sends out is recorded as a ticket and placed in the board's queue; the worker at home comes to collect it and posts a receipt when done. The cloud has no direct login to my home machine, and the worker only runs compute entry points allowed locally. When the home machine is offline, the cloud keeps doing work that needs no compute and does not resend jobs.
- **The model that does the work and the model that reviews it come from different vendors.** Work done by one vendor's model is reviewed by another's, and the session that executed a ticket never signs off on it.

## From idea to result

### 1. Where ideas come from

The agents propose the research ideas themselves. What follows is how it worked during the broad-screening phase in mid-November; on 22 November I narrowed new research to a single line and paused new broad screening (see "Where I step in"). Ideas mainly come from three places:

- **Dataset documentation.** Going through EEG datasets on OpenNeuro, MOABB and similar sources, reading the acquisition notes, event markers and published uses, and asking whether the data can answer a question that is still open.
- **Weak points in published claims.** For example, when a paper reports an accuracy, the agent checks how the test set was split and whether time drift or eye movement could explain the result.
- **Unfinished questions from earlier work.** Each study ends with open objections, and the next round picks up from there first.

In the first week after scaling up, the system looked at 146–149 questions; as of 1 December, 90 direction folders remain. Since 21 November every new question first goes through a shared duplicate index, so the same question does not come back under a new name.

The first criterion I set for choosing questions is the **ceiling of the result**: assume the idea is entirely right, and ask which published claim, or which BCI analysis decision, it would change. A small gain on one dataset, a model swap or an extra control does not qualify.

### 2. Screening: three tiers

| Tier | What happens | Resources |
|---|---|---|
| Paper screen | Check for direct precedents, then check against the original data documentation that the key observation actually exists. Metadata only, no waveforms. | Almost no compute |
| Small-sample development | At most a day of work on the data, comparing the target signal with common confounds: muscle, eye movement and time drift. One or two items at a time. | Small compute |
| Formal study | Pre-registered. Confirmatory results are seen only after the plan is frozen. At most two at once. | Full compute and independent review |

Before an idea moves to the next tier (the system calls this "promotion"), four things must be written down: **the budget cap for the tier, why it is worth it, the predicted result, and which result would make me admit I was wrong.** No promotion without the last one.

Within the existing authorization, choosing questions, promoting, adding investment and closing studies are the agents' decisions; I only ask that the reasons go into the briefing. In practice most questions stop at the paper screen: the first week after scaling up produced zero new formal studies.

### 3. When a result counts

- **Freeze, then score.** The plan, code and decision rules are all fixed before confirmatory results are seen. The final test data is set aside and scored once, after the algorithm is locked.
- **No casual rule changes after seeing data.** If a change is truly needed, I only allow reversible, scientifically justified adjustments. Another vendor's model rules on it independently, the result under the original rule is still reported, and the change goes into a deviations log pinned to the top of the next briefing.
- **Two independent reviews at key points.** Freezing, promotion, the first real scoring and major conclusions each need review by models from two different vendors.
- **Failures stay on record.** A first run that broke on data loading is never deleted; after the fix the study is re-frozen and rerun, and both runs stay in the record. An engineering error is never used as a reason to exclude participants.
- **Tools are tested first.** The data-checking tool is first tested on deliberately corrupted data with clean controls: 34 of 37 runs scored full marks. One limitation: the generator and the agent under test share a system user, so answer isolation is limited.
- **Judgement is tested separately.** Nineteen real past decisions were rolled back to the material visible at the time. Reference answers were locked first, then the system answered and was graded blind: error prevention 6/6, question choice 4/5, false alarms on clean items with nothing wrong 0/4. The release rule was fixed in advance: below 60% on error prevention or question choice, or above 30% false alarms, go back and fix the system; at least 75% on both with acceptable false alarms before real questions are released. This is a retrospective process trial. It does not show that the system does better science as it iterates; that needs prospective tests on questions it has not seen.

## What the hourly engine checks

A system timer starts the main engine at :10 every hour. Each round has a time limit, and only one round runs at a time.

**Before a round, an outer program checks four things. If any fails, no new research starts:**

1. whether the board's pause switch is on, or something is waiting for my decision;
2. model subscription quota: it reads the official 5-hour and weekly windows and stops if either reaches the stop line or cannot be read. The stop line lives in configuration only I can change; near the line, quota is checked again before every dispatch;
3. whether the authorization is valid: new research is explicitly permitted, and the research scope, permitted data and protected rule files are all readable;
4. whether the task ledger (the record of every dispatched task and its state) and the research state can be read.

**Once those pass, the research lead works in this order:**

1. check the whole pipeline: are the coordinator, workers and queue healthy;
2. read the rules, goals, the last handover and the current decisions on the board;
3. reconcile first: work dispatched in an earlier round whose state is unknown is checked by its original ticket number against artefacts and receipts. Anything that cannot be confirmed is marked "unknown" and is not resent just because a session dropped;
4. then decide which observation deserves the next unit of compute, stating which published claim it affects, what two rival explanations predict for the same observation, and whether real data can tell them apart;
5. close out: predictions, measurements, gaps and next steps go into the project record, and the board briefing is updated at fixed times.

Empty rounds are recorded as empty. Engineering progress is never reported as research progress.

## Two other rhythms

Besides the hourly engine, two components run at other frequencies:

- **Resident coordinator.** Every 30 seconds it fills free worker slots, with at most two memory-heavy jobs at once, after checking the pause switch, quota and global slots. The coordinator round, the one that thinks, wakes on events: a worker returns, host compute finishes, a file or time registered in the last round arrives, pending rulings or current decisions change, a pause is lifted, or quota is restored. Rounds are at least 15 minutes apart, with a fallback run once 3 hours have passed since the last one. If the coordinator does not acknowledge within 3 minutes, the channel locks until a person clears it or hands it to the other vendor.
- **15-minute watch.** It writes a heartbeat. If the engine has not updated the board for several hours, it pins an alert to the top of the list I read every day and removes it when the engine recovers. When the research status changes, it asks another vendor's model, with all tools disabled, for an independent second opinion.

## Where I step in

I do not approve questions one by one. I step in at these points:

- **Setting limits.** The goal file has a section of hard constraints that the agents' self-iteration may not edit, such as which sealed data must never be touched and where the quota stop line sits. Quota and authorization settings live in a system directory the agents cannot write to.
- **The pause switch.** One master switch on the board. While it is on, each round writes one log line and exits. I used it on 25 November; the project home page gives the current status.
- **Updating the "current decisions".** These are conclusions I reach in conversation with the coordinator in an interactive window, written as numbered, versioned resolutions. The engine and the coordinator read them at the start of every round and record which version they used in their receipts.
- **Decisions by receipt.** Some changes of direction I issue directly as a board receipt. On 22 November, for example, I narrowed new research to one line (auditory-imagery EEG) and stopped new broad screening; work already in flight continues to be checked under its original ticket and input version.
- **Reading the scheduled briefings.** There are five fixed times a day, updated only when there is news. Milestones go on top: promotion to a formal study, freezing, unblinding, closing, and changes to the engine's behaviour.
- **Only these wait for me:** new spending, new permissions, logins and accounts, publishing anything in my name, using the lab, and irreversible actions. Everything else within the existing authorization the agents do first and report afterwards.

## Hardware and models

The total compute is small, within one researcher's budget:

| Resource | Rough scale | Role |
|---|---|---|
| A Linux cloud server | Entry-level, CPU only | The standing post: hourly engine, coordinator, watch, metadata checks, small synthetic experiments |
| Workstation at home | One consumer GPU | Reading real waveforms, training and evaluation |
| Rented cloud compute | Pay per use, with a spending cap | Jobs too big for one machine, after a cost comparison |
| Project board (a second small server) | — | Pause switch, current decisions, receipts, compute task queue; also where I check progress |
| Models | Subscriptions with three vendors | OpenAI Codex as hourly research lead and resident coordinator; Claude for independent review and interactive coordination; Gemini for long literature reading |

I reach the agent sessions on the server from any device through a remote terminal tool. Early on (October) the engine ran on the workstation at home; in mid-November I moved the whole setup to the cloud server.

## Worth borrowing, and not

**Worth borrowing:**

- continuity through files, not model memory: goals, current decisions, task ledger and research state are stored separately;
- separate ledgers for "was it delivered" and "which scientific claim did it change";
- writing down the observation that would change your mind before promoting;
- execution and review by different vendors;
- marking unknown state as unknown instead of resending.

**Not worth copying as is:**

- the machine topology and the frequency of each timer;
- the value of the quota stop line;
- the board service itself. A shared directory and a pause file would do the same job.
