# autoresearch

[简体中文](README.zh-CN.md) · [Research record](docs/2026-11-27-evidence.md) · [Runnable check](checks/ds003420/README.md)

autoresearch is a multi-agent EEG research project I maintain. I want to understand what a decoder learns from the electrical activity recorded at the scalp, and how to assess the scientific decisions we delegate to agents. The agents work with public datasets. They check prior studies, write down predictions, implement and run analyses, and hand the evidence to a reviewer who did not perform the work.

The project began with a practical question. Can a decoder still recognize mental workload when someone puts the electrode cap back on another day? On Hinss2021, an agent searched nine participants' recordings. It tried calibrating frequency bands separately, changing classifiers, and combining predictions from shorter crops within a time window. After six rounds, the selected method was evaluated once on six participants held out of the search. It beat the resting-state calibration baseline by **2.6 percentage points** in balanced accuracy (recall averaged across workload classes), and by **5.7 points** with muscle artifacts suppressed.

A later check of the search group's raw recordings traced the calibration segment to the **end of the session**. Two electrode labels, FT8 and FT10, were also swapped. We kept the scores. The practical question remains open: would one minute of rest *before* the task give a new user the same benefit? Following that result back to its source became a second line of research in its own right.

## How a question becomes a study

| Stage | What the agents do | What determines the next step |
|---|---|---|
| Screen a question | Read prior work and inspect the released stimuli, labels, timing and splits. Write down two explanations the study could distinguish. | Has someone answered this already? What observation would separate the explanations? A question can close here if the data cannot distinguish them. |
| Develop a test | Check events and labels on development participants. Run baselines and controls, and keep a record of failed attempts. | Identify which observations came from development data and which arose after inspecting the results. Decide whether a held-out test is warranted. |
| Confirm and audit | Freeze the prediction, decision rule and evaluation before unblinding. Evaluate the sealed set once. An independent reviewer checks the result against the original rule and traces the interpretation back to the recordings. | Record support, contradiction or insufficient evidence. If a premise fails, record that too. The original prediction and its score remain available. |

The project tracks both **claims about EEG** and **decisions the agents made**. A drop in accuracy under a stricter split is a result about a decoder. Whether the agent anticipated the drop, or changed its explanation after seeing it, can only be assessed against what it wrote beforehand.

## How the agents work together

An hourly research lead decides which questions to continue, advance or close. A persistent coordinator dispatches work as tasks and reviews arrive. Workers submit analyses and evidence. Codex and Claude review each other's work, with two independent reviews for protocol freezes, advancement and major conclusions. A shared task ledger lets a later research round resume from the evidence already collected.

```mermaid
flowchart LR
  subgraph guard["Protected controls"]
    direction TB
    rules["Read-only spending limits,<br/>pause switch and authorization"]
    hold["Sealed confirmation set<br/>One unblinding by rule"]
    rules ~~~ hold
  end
  subgraph team["Autonomous research"]
    direction TB
    lead["Hourly research lead"] --> coord["Event-driven coordinator"]
    coord --> workers["10–14 concurrent workers"]
    workers <--> review["Cross-vendor review<br/>Codex and Claude"]
    review --> ledger["Single task ledger"]
  end
  subgraph ext["External"]
    direction TB
    data["Public datasets"]
    gpu["GPU hosts"]
    person["Human operator"]
    data ~~~ gpu ~~~ person
  end
  guard -->|constrains| team
  team --- ext
```

The system administrator controls research authorization, spending limits and the pause switch. Agents can choose work within that authorization. A change to a criterion after results are known requires adjudication by the other vendor's model, and the report retains the outcome under the original criterion.

## Research in progress and results to date

As of November 27, 2026, the active question concerns **auditory imagery**. The ds004517 dataset has seven participants and 1,764 trials. Can a decoder recognize unseen concepts when entire cue images and recording blocks are held out? The first participant has passed the technical preflight. There is no effect estimate yet. Each concept has a fixed cue image, so a successful decoder would still leave open the contribution of the visual cue. [Dataset](https://openneuro.org/datasets/ds004517)

Two lines of completed work illustrate the questions we can already answer.

- **How much can evaluation design raise a score?** When workload was tied to recording time, the difference in AUC between random and stricter splits was **+0.092 and +0.111** on two datasets. The second result crossed the threshold and still counted as a forecast miss. The motor-imagery and P300 studies also retain their missed forecasts. [Six predictions, intervals and measurements](docs/2026-11-27-evidence.md#where-our-predictions-missed)
- **What claim can the released records support?** We have checked event onset times, image overlap across training and test sets, and whether the time between markers could accommodate a paper's trial sequence. The three case records give the denominator for each finding and the questions the data leave open. [Three checks on public data](docs/2026-11-27-evidence.md#three-checks-on-public-data)

**How well do the agents themselves perform?** Generated data checks include known issues and clean controls. Agents earned full marks on 34 of 37 runs. A separate pilot replays 19 historical decisions with only the evidence available at the time, then grades the answers blind. From November 12–25, 2026 the system logged 2,131 tickets. Its first week of scaling covered 146–149 questions and produced zero new formal studies. [Evaluation readouts and limitations](docs/2026-11-27-evidence.md#how-we-measure-the-agents)

## Run an evidence check

This repository holds the project overview, dated research records, figure data and standalone reproduction scripts. From the repository root, run the following with Python 3.9 or later.

```sh
python checks/ds003420/check.py
```

The script downloads 55.44 MB of public metadata from a fixed snapshot and compares event rows with EEG trigger markers. Read as seconds, **0/592** onsets fall inside the recordings. Dividing by 1,000 puts **592/592** inside and aligns each one with a trigger onset. At 1,000 Hz, milliseconds and sample indices produce the same alignment, leaving the intended unit unresolved. [Method and output fields](checks/ds003420/README.md)
