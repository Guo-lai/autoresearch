# The autoresearch architecture

[Project overview](../README.md) · [简体中文](architecture.zh-CN.md)

This is the design recorded on November 27, 2026. Three responsibilities changed repeatedly: deciding what to do next, scoring the result, and recovering enough context for a new session to continue the same study. Each began as a problem within a single run. Over time each acquired its own records and decision owner.

## From one candidate program to a continuing study

The original v3 input was a bounded task contract. Within it, an agent could propose algorithms, revise code and select the next attempt using development scores. The EEG evaluator presented test windows one at a time and replayed them in two fresh environments to check that the same window received consistent predictions. The baseline and candidate used the same evaluation episodes. Two full development replays agreed on all 72 episodes. Replay could detect some order dependence. Source review still preceded the held-out test. Approval was bound to the candidate version, with one final evaluation for the approved program.

Once the agents started proposing the *next study*, the system also needed to remember **why an earlier explanation had been abandoned**. Goals, plans, journals and a runbook persisted outside any one conversation. Two kinds of evidence were recorded separately. One tracked EEG claims and their supporting data. The other preserved what an agent predicted before seeing results, what changed its mind and who checked. Hinss illustrated the distinction: the held-out score survived a raw-recording check, while the interpretation about calibration *before* the task had to narrow.

The remote machine began as an adviser. It received compact status reports from the local engine and sent back an opinion. The local engine recorded whether it adopted that advice. The remote engine took over research decisions on November 13. On November 21 a scheduled coordinator round delivered revised task materials to four real tickets, three of them new screens. The following day the maintainer narrowed authorization. The same dispatch path would now advance the selected study and collect already-issued work. The infrastructure persisted while the scientific scope changed.

## Decision ownership and the return path for evidence

```mermaid
flowchart TD
  person["Maintainer: goals, authority, pause"] --> decision["Current decisions and protected controls"]
  decision --> lead["Hourly research lead"]
  decision --> coord["Event-driven coordinator"]
  lead -->|Claim and observation to test| coord
  coord -->|Versioned work order| worker["Executing agent"]
  worker -->|Public data access and computation| host["Windows compute host"]
  host -->|Run receipt| coord
  worker -->|Deliver artifact| coord
  coord -->|Request independent review| review["Independent review sessions"]
  review -->|Review receipt| coord
  coord -->|Reconciled evidence and open decisions| lead
```

- **Maintainer and interactive coordinator.** The maintainer sets the research scope, resources and permissions, and controls pause and resumption. The interactive coordinator maintains the current decision record. The lead and standing coordinator read its revision at the start of a round and include it in their receipts. Conflicting decisions or unverifiable authorization hold the affected new work.
- **Hourly research lead.** The lead owns scientific questions, competing explanations, advancement, protocol freezes and major interpretations. The November 21 revision ties the next investment to an unresolved objection and asks the lead to record in advance which observation would change its mind.
- **Standing coordinator.** This role identifies what is blocking progress, reconciles returns, arranges reviews and dispatches independent work while dependencies are pending. The November 26 revision assigned standing coordination to Codex, with Claude continuing as an independent reviewer. The coordinator registers files, compute jobs or times it is waiting for. Worker returns, changed decisions and release of a pause can wake it, with a three-hour fallback. The configured concurrency range is 10–14, with a target of 12. Actual dispatch depends on the work that can proceed independently.
- **Execution, computation and review.** The remote side handles research decisions, orchestration, metadata checks and small synthetic tasks. Real waveform reads and data computation go to the Windows host. Another party reviews the executor's artifacts. Freezes, advancement, the first real scoring run and major conclusions require two independent reviews. The session that did the work cannot sign off on it. Low-risk, repeatable engineering steps that do not train, score or unblind can proceed after self-tests.

## Recovering an interrupted study

Suppose a computation has been dispatched and the coordinator ends before it receives the result. Its successor starts with the original ticket and input version, then looks for the corresponding artifact and review receipt. It accepts demonstrated completion and retains an unknown state if evidence is missing. Loss of the session does not itself authorize duplicate computation. A November 21 check of an interrupted round found completion evidence for five of twelve tickets. The other seven remained unknown. Later rules allow one bounded retry for a verified engineering delivery failure, linked to the original order.

The task ledger records what was delivered. Research state records which claim the result changes. Reading all required windows for a participant, for example, resolves a technical dependency. An inference about generalization still requires the specified scoring, hold-out and review. The auditory-imagery study sat between those milestones when research was paused on November 25.

## Measuring improvements in the system

| What is being tested | Evidence available | Open question |
|---|---|---|
| Data-audit tools | Randomized cases and clean controls. Full marks on 34 of 37 runs. | The generator and agents share a system user, which limits answer isolation. |
| Execution and recovery | Version checks, duplicate identification, actual ticket intake and interrupted-round reconciliation can be tested separately. | Each validates the execution path exercised. Reading back deployed files alone cannot establish that a complete study ran. |
| Scientific judgment | Nineteen historical decisions replayed blind with the information available at the time. Error catching 6/6, topic selection 4/5 and false alarms on clean cases 0/4 were reported separately. | Evidence of improvement across iterations still requires predictions made in advance and independent judgments on later, unseen studies. |

### Records behind this account

The October 20–23 v3 gate reports and EEG evaluation contract document the first working system. The October 29–31 formal-run handoff, prediction reconciliation and Docker Claude's dated research-direction note establish the origin of the first study and subsequent change of direction. The November 9–13 remote-adviser acceptance, workload-study retrospective and ownership transfer distinguish the two sides of the migration. The November 19 first-week readout, November 21 deployment receipt, decision revision 13 and November 25 pause record document the later system. The six date ranges in the overview come from the project's November 21 historical accounting. This page summarizes the records. Original conversations, operational ledgers and protected configuration are retained in the operating environment.
