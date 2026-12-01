# autoresearch

[简体中文](README.zh-CN.md) · [How it runs](docs/how-it-runs.md) · [Architecture and design history](docs/architecture.md) · [EEG studies and reproducible checks](docs/2026-11-27-evidence.md)

I started autoresearch to ask **how far AI can take a research project on its own when given a field, resources and clear limits**. EEG and brain–computer interfaces are my testing ground. I maintain the system, set its scope and decide where to invest. The agents proposed the specific research ideas, including the algorithms tried on Hinss2021, the BCI evidence audits and the auditory-imagery study.

The first milestone was to get one study all the way through. A negative or inconclusive result would count. The first formal run produced an algorithm, a held-out evaluation and a manuscript draft. It also exposed a gap between passing a test and understanding what the test established. Later iterations gave the agents responsibility for choosing questions, checking interpretations, resuming work across weeks and deciding when to stop.

**What this repository is.** It is the project record: how the system evolved, what the agents proposed and checked in EEG research, which advance predictions failed, and one check anyone can recompute. The production code (about 7,700 lines of Python) is tied to my accounts, machines and project board, so it stays private. [How it runs](docs/how-it-runs.md) explains where ideas come from, how they are screened and validated, what the hourly engine checks, where I step in and which hardware is involved; [system/](system/README.md) has simplified skeletons of the main components. For how the researcher and the agents divide work and hand off day to day, see [ResearchFlow](https://github.com/Guo-lai/researchflow-open).

<details>
<summary>A few terms used below</summary>

- **Ticket**: one task assigned to an agent, with an ID and the versions of the inputs it used.
- **Advancement**: a candidate question moves from paper screening to small-sample development to a formal study, with more compute and data at each step.
- **Freeze**: fixing the plan, code and decision criteria before any confirmatory result is seen. A needed fix, such as a broken data reader, may only be made before the confirmatory score is viewed; it is logged and the study is frozen again.
- **Sealed evaluation / held-out data**: test data kept unseen and scored once, after the algorithm version is locked. The first real scoring on it needs separate authorization; an engineering check that only confirms the data load, without scoring, does not count.
- **Reconciliation**: the coordinator confirms that returned work matches the original ticket and input versions before counting it as done.
- **v3**: Sakana AI Scientist v3, the open-source research agent used in the first stage.

</details>

## How the architecture evolved

These six periods follow the project's historical accounting. Its sixth period ends at midday on November 21. Changes after that cutoff are described separately.

| Period in 2026 | Question at the time | What changed in practice |
|---|---|---|
| **1 · Oct 19–23 · Connect the research workflow** | Could an existing AI scientist deliver a candidate to a real final evaluation on the local machine? | Sakana AI Scientist v3 ran in WSL and Docker. A circle-packing task exercised the separate evaluation process. Evaluation ran through, while manuscript generation repeatedly stalled. A custom EEG task contract followed, with baseline, crash and repeated-replay checks on the evaluator. |
| **2 · Oct 24–30 · Complete a held-out study** | How can the agent revise an algorithm repeatedly and still have just one final test? | An outer driver added stage recovery, source review and pause handling. Approval was tied to the reviewed candidate. On Hinss2021 the agent searched six rounds on nine development participants, tested the selected candidate once on six held-out participants and wrote an internal draft. Three models separately sealed their own predictions beforehand. |
| **3 · Oct 31–Nov 6 · Audit the scientific claim** | Once a score passes, what supports the interpretation in the paper? | A check of the raw recordings traced the calibration rest to the end of the session. The agents retained the score, narrowed the claim and proposed auditing evidence across public BCI datasets. The project began tracking EEG findings and agent judgments separately. Long jobs went to a persistent runner, with plans and journals carrying work between rounds. |
| **4 · Nov 7–11 · Freeze protocols and replicate** | How should a multi-dataset study recover from a reader failure while preserving the first run? | A local Docker engine coordinated hourly, with computation and review assigned separately. The workload audit preserved its failed first run, repaired the reader before confirmation scores were inspected, refroze and reran. An independent implementation checked trial identities and fold assignments. The remote machine initially supplied a second opinion from a compact status report. |
| **5 · Nov 12–19 · Delegate research decisions** | What would the agents choose if the maintainer stopped assigning one study at a time? | On November 13 the remote engine took responsibility for selecting, advancing and closing authorized studies. Local execution remained available. Questions progressed from paper screening to development checks to formal studies. Frozen historical decisions were replayed to assess judgment separately. The scale-up week covered 146–149 questions and opened zero new formal studies. |
| **6 · Nov 20–21 · Change how the next experiment is chosen** | A queue can stay busy while rediscovering the same question under a new name. | Screening began sharing a duplicate index. Before advancing, agents recorded a prediction, an observation that would change their minds and a resource ceiling. After an interruption the coordinator reconciled original ticket IDs, input versions and receipts, leaving unknown outcomes unresolved. A scheduled coordinator round delivered materials from the revised workflow to real tickets. |

**November 22–27 brought a further change.** The maintainer narrowed new scientific work to the agent-proposed auditory-imagery study and stopped new broad screening. Parallel work could continue within that study. The hourly lead retained scientific advancement, protocol freezes and major interpretations. The standing coordinator gained routine decision authority and wakes on returns from workers or reviewers and changes in registered wait conditions. Public-data downloads, waveform reads and computation are assigned to the Windows host. The maintainer paused research on November 25. The board still showed a pause on November 27. The first participant had passed technical preflight, with no effect estimate yet.

## How a task moves through the system

The research lead decides **which observation is worth the next allocation of compute**. The standing coordinator turns that decision into independent work orders, routes computation to the host and sends review to another party. When work comes back, the coordinator checks the ticket, input version and delivered artifact before returning evidence that could change the claim. The research goal, prior prediction, unresolved objection and supporting result persist across sessions.

In the auditory-imagery study, each concept has a fixed visual cue. Metadata checks and synthetic controls can be prepared in parallel. An engineering check on a waveform, the first scored run and an interpretation of its result each require different evidence and authority. See the [architecture notes](docs/architecture.md) for the roles, review rules and recovery path.

## What you can check here

- **Reproduce an audit.** From the repository root run `python checks/ds003420/check.py`. It downloads 55.44 MB of public metadata and checks 592 event rows against acquisition markers. Alignment is reproducible. At 1,000 Hz, the evidence leaves milliseconds and sample indices indistinguishable. [Run instructions](checks/ds003420/README.md)
- **Inspect the predictions.** The research record preserves six forecasts alongside their estimates, intervals and misses. It also reports generated data checks and a 19-item replay of historical decisions. The replay pilots an evaluation procedure. Whether successive architectures improve scientific judgment remains a prospective question. [Research record](docs/2026-11-27-evidence.md)
