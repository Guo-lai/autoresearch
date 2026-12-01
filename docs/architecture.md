# autoresearch architecture and iterations

[Back to project home](../README.md) · [简体中文](architecture.zh-CN.md) · [How it runs](how-it-runs.md)

As of 27 November 2026. Three things changed most across iterations: who decides the next step, which program may produce a score, and how a new session finds the same study again.

## Evaluator: searching within a given task

v3 takes a bounded task contract. Within it the agent proposes candidate algorithms, edits code and picks the next round by development score. The EEG evaluator feeds test windows to the candidate one at a time and replays them in two fresh processes, checking that the same window gives the same output; baseline and candidate use the same evaluation units. Two full development replays matched cell for cell across 72 evaluation units. Repeated replay catches some order dependence; source review is still needed before sealing. Approval is bound to the candidate version, and the evaluator opens the sealed test once, for the last approved version.

## Two records: claims and judgements

Once agents propose the next study themselves, they need to remember why an explanation was dropped. Two records are kept apart: one tracks on which data an EEG claim holds; the other keeps the agent's judgement before seeing results, whether it later changed, and who checked it. Hinss2021's "pre-task rest" is the example: the sealed score stands, but the claim about real use had to be narrowed.

## Roles and evidence flow

```mermaid
flowchart TD
  person["Maintainer: goals, authorization, pause"] --> decision["Current decisions and protected configuration"]
  decision --> lead["Hourly research lead"]
  decision --> coord["Event-driven resident coordinator"]
  lead -->|claim for this round, observation to test| coord
  coord -->|tickets with input versions| worker["Execution agent"]
  worker -->|public-data reads and compute| host["Local compute workstation"]
  host -->|run receipts| coord
  worker -->|submitted artefacts| coord
  coord -->|independent review| review["Independent review session"]
  review -->|review receipts| coord
  coord -->|reconciled evidence, pending rulings| lead
```

- **Maintainer**: sets scope, resources and authorization, and controls pause and resume. Current decisions carry a revision number; the lead and coordinator read them at the start of each round and cite the version in receipts. When decisions conflict or authorization cannot be verified, the affected new actions wait.
- **Hourly research lead**: chooses the claim, compares the preferred explanation with alternatives, and decides promotion, freezing and which evidence is large enough to rewrite a conclusion. Since 21 November every new investment must answer an open objection, with the observation that would change the judgement written down in advance.
- **Resident coordinator**: finds what blocks the main line, collects work, completes materials, schedules reviews, and keeps dispatching independent work while waiting. Since 26 November Codex holds this role and Claude does independent review. Concurrency range 10–14, default 12.
- **Execution and review**: the cloud side judges, coordinates, checks metadata and runs small synthetic experiments; real-waveform computation goes to the local workstation. Low-risk, rerunnable engineering steps that do not train, score or unblind may self-test and continue.

## Recovering from an interruption

If computation has been dispatched and the coordinator session ends before the receipt arrives, the successor looks up artefacts and review receipts by original ticket ID and input version. Only work that can be shown complete is reconciled; the rest is marked unknown, and the same computation is not resent because a session was lost. A real interruption on 21 November involved 12 tickets: completion evidence was recovered for 5, and 7 stayed unknown. A later rule allows one limited resend for a confirmed engineering failure, with the new receipt tied to the original ticket.

The task ledger answers "was it delivered"; research state answers "which scientific claim changed". For example, the workstation loading every target window for one participant unblocks the loading stage, but whether a model generalizes still requires the specified scoring, held-out data and independent review. The auditory-imagery line was between those two steps when it paused on 25 November.

## Migration

At first the remote server was only a judge: it read a compact status from the local engine and sent back advice. From 13 November the roles reversed and the cloud engine drives research. On 21 November a scheduled round carried the revised materials into four real tickets, three of them new screens; the next day authorization narrowed, and the same entry point has since advanced only the designated line and reconciled tickets in flight.

## Is the system improving

| Object | Evidence | Open |
|---|---|---|
| Data checks | Randomized data variants with clean controls; 34 of 37 runs scored full marks. | The generator and the agent under test share a system user; answer isolation is limited. |
| Running and recovery | Version checks, duplicate-task detection, real ticket intake and interruption reconciliation can each be replayed. | Each verifies only the path taken at the time; reading back deployment files does not prove a complete scientific run. |
| Scientific judgement | 19 historical decisions rolled back to the material visible at the time, frozen, graded blind: error prevention 6/6, question choice 4/5, false alarms on clean items 0/4. | Showing that iteration improves research needs advance predictions and independent rulings on unseen questions. |
