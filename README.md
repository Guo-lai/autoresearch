# autoresearch

[简体中文](README.zh-CN.md) · [Milestones](milestones/README.md) · [How it runs](docs/how-it-runs.md) · [Architecture and iterations](docs/architecture.md) · [EEG studies and checks](docs/2026-11-27-evidence.md) · [Tokens, compute and workload](docs/tokens-and-workload.md)

A multi-agent system that does research autonomously on public EEG / brain–computer interface data. The agents propose questions, screen them, run and cross-review the work, and decide when to stop; the maintainer sets scope, resources and a pause switch. The Hinss2021 algorithm, the evidence audits of public BCI datasets and the auditory-imagery line were all proposed by the agents.

This repository holds how the system runs, how its architecture evolved, research results reconciled against advance predictions, one reproducible check, and [skeletons](system/README.md) of the main components. The production code (about 7,700 lines of Python) is private. For day-to-day human–AI collaboration, see [ResearchFlow](https://github.com/Guo-lai/researchflow-open).

## Results at a glance

- **Scale**: 2,131 tickets from 12 to 25 November, 2,038 completed, 313 of them cross-vendor reviews; 163 hourly rounds, 711 paper screens, 93 provenance audits of published datasets. About 8.4 billion tokens over five weeks (including cache, a lower bound), 95.5% of them cache reads; 78% went to the last two phases, which opened zero new formal studies. See the [breakdown by phase](docs/tokens-and-workload.md).
- **Findings checkable against public material**: ds003420 event onsets have an ambiguous unit; in ds005589, 48.6% of test presentations reuse an image seen in training; in ds006465, 184 of 196 deduplicated marker gaps are shorter than the 23-second trial the paper describes. See the [studies](docs/2026-11-27-evidence.md).
- **Milestones**: the Hinss2021 manuscript (third-round draft) and three formal studies (M11 motor imagery, M13 P300, M15 workload), with advance predictions, cross-vendor reviews, analysis code and independent replication code. See [Milestones](milestones/README.md).
- **Advance predictions**: one of six hit; all misses are on record.
- **Status**: narrowed to the auditory-imagery line on 22 November; paused by the maintainer on 25 November. As of 27 November the first participant had passed technical preflight, with no effect estimate yet.

## How it runs (summary)

An hourly engine on an always-on Linux cloud server chooses and promotes questions; a resident coordinator dispatches, checks returned work and schedules reviews; computation on real data runs on a local GPU workstation. Questions move through paper screening, small-sample development and formal study, with a prediction and a would-change-my-mind condition written before each promotion. Freezing, promotion, first real scoring and major conclusions each need independent review by models from two vendors. Details: [How it runs](docs/how-it-runs.md).

<details>
<summary>Terms</summary>

- **Ticket**: one task assigned to an agent, with an ID and input versions.
- **Promotion**: a question moves from paper screening to small-sample development to a formal study.
- **Freeze**: fixing the plan, code and decision criteria before confirmatory results are seen. A needed fix, such as a broken data reader, may only be made before the confirmatory score is viewed; it is logged and the study is frozen again.
- **Sealed evaluation / unblinding**: test data kept unseen and scored once after the algorithm is locked. The first real scoring on held-out data needs separate authorization.
- **Reconciliation**: confirming that returned work matches the original ticket and input versions before counting it as done.
- **v3**: Sakana AI Scientist v3, the open-source research agent used in the first stage.

</details>

## Iterations

| Period in 2026 | Problem | Change |
|---|---|---|
| **1 · Oct 19–23 · Connect the workflow** | Can an existing AI scientist reach a real final evaluation? | Sakana AI Scientist v3 in WSL and Docker; candidates submitted through a separate evaluation process. Evaluation ran through; manuscript generation repeatedly stalled. An EEG task contract followed, with baseline, crash and repeated-replay checks on the evaluator. |
| **2 · Oct 24–30 · First held-out study** | How can the agent revise an algorithm repeatedly and still have one final test? | Stage recovery, source review and pause handling; approval tied to the reviewed candidate. Six rounds of search on nine Hinss2021 development participants, one test on six held-out participants. Three models sealed their own predictions beforehand. |
| **3 · Oct 31–Nov 6 · From scoring code to auditing claims** | Once a score passes, does the paper's interpretation hold? | The raw recordings showed the calibration rest came from the end of the session: the score was kept and the claim narrowed. The agents then proposed evidence audits across public BCI datasets. EEG findings and agent judgments are tracked separately; plans and journals carry across rounds. |
| **4 · Nov 7–11 · Freeze protocols and replicate** | How to fix a reader failure and still keep the first run? | A local Docker engine ran hourly, with computation and review separated. The workload audit kept its failed first run, repaired the reader before confirmatory scores were seen, refroze and reran; an independent implementation checked trial identities and fold assignments. |
| **5 · Nov 12–19 · Hand question choice to the engine** | With the maintainer assigning studies one by one, the agents' own choices cannot be tested. | From 13 November the cloud engine selects, promotes and closes studies; three-tier progression and replay of historical decisions added. The scale-up week covered 146–149 questions and opened zero new formal studies. |
| **6 · Nov 20–21 · Change how the next step is chosen** | The same question can return under a new name. | A shared duplicate index at screening; a prediction, a would-change-my-mind condition and a resource cap before promotion; after an interruption, reconciliation by original ticket and input version, with unknown outcomes kept open. |
| **Nov 22–27 · Roles adjusted** | — | Narrowed to the auditory-imagery line. The hourly lead keeps promotion, freezes and major interpretations; the resident coordinator gets routine decision authority. Paused on 25 November. |

## Reproduce

From the repository root run `python checks/ds003420/check.py`. It downloads 55.44 MB of public metadata and checks 592 event rows against acquisition markers: alignment reproduces, but at 1,000 Hz milliseconds and sample indices cannot be told apart. [Instructions](checks/ds003420/README.md)
