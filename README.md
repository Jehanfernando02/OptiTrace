<p align="center">
  <img src="docs/images/banner.png" alt="OptiTrace: measure what each service's telemetry is worth, then allocate monitoring tiers within a budget" width="100%">
</p>

<p align="center">
  <img alt="status" src="https://img.shields.io/badge/status-research%20prototype-F59E0B">
  <img alt="python" src="https://img.shields.io/badge/python-3.11%2B-14B8A6">
  <img alt="scope" src="https://img.shields.io/badge/scope-offline%20replay-0B1F33">
  <img alt="licence" src="https://img.shields.io/badge/licence-MIT-64748B">
</p>

**OptiTrace** helps a team decide *how much monitoring each microservice should get* when the budget is limited. Instead of guessing, it measures how much each service's telemetry actually helps root cause analysis (RCA), then picks a **Basic**, **Medium** or **Deep** tier for every service within the budget. Every tier comes with a reason.

> Final-year research project: W.B. Jehan Ravishka Fernando, Informatics Institute of Technology (University of Westminster).

---

## Why this exists

Telemetry (metrics, logs, traces) is how engineers find the faulty service when something breaks. But keeping all of it costs storage, network and runtime, and heavy monitoring can slow the system itself. So teams give some services deep monitoring and others only the basics, and they usually decide this by judgement.

The risk is simple: **an RCA tool cannot find a culprit whose data was never collected.**

OptiTrace asks a measurable question instead:

> *How much does each service's telemetry improve diagnosis, and how should a limited budget be spent because of it?*

---

## How it works

<p align="center">
  <img src="docs/images/pipeline.png" alt="OptiTrace pipeline, Stages 0 to 7" width="85%">
</p>

| Stage | What it does |
|---|---|
| **0. Parse** | Parsers read Docker Compose, Kubernetes, Terraform and README files. A **read-only** language model (no tools) fills gaps, with an evidence check. An engineer approves every fact. |
| **1. Profile and floors** | Scores each service on exposure and dependants. The engineer sets **floors**: minimum tiers (for example, *payments is at least Medium*). |
| **2. Table** | Builds the service × metric-group table that Stage 3 fills in. |
| **3. Measure** | **Masked replay** (see below) with two RCA methods, BARO and CorrGraph. |
| **4. Estimate** | A lookup table (fault type × metric group) plus a structure prior (dependants, centrality, depth) estimates cells that were not measured. A learned estimator is an *optional extra*, kept only if it beats the lookup table on held-out systems. |
| **5. Allocate** | A multiple-choice knapsack, solved by dynamic programming, picks one tier per service within budget, never below a floor. |
| **6. Validate** | Compares the plan against simple rules at the same budget. |
| **7. Plan** | Outputs each service's tier, **reason**, and **provenance** (measured, predicted, or engineer-confirmed). |

If there are no labelled incidents, a **cold-start path** skips Stage 3 and builds the plan from structure alone. Every cell is then marked *predicted*.

### The measurement: masked replay

<p align="center">
  <img src="docs/images/masking.png" alt="Masked replay: one service x metric-group cell is replaced by its pre-fault average" width="90%">
</p>

For one service and one metric group, the recorded fault window is re-run with that cell replaced by the service's **pre-fault average**. The RCA tool still gets a complete input, so it still runs. The value of that cell is:

```
DV(service, group) = MRR_full − MRR_masked
```

A large drop means the telemetry mattered. A drop near zero means it did not. **Zero and negative values are kept**, because they are informative.

Masking is per cell, not per whole service. A placebo mask is run as a control. Because two services can carry the same signal, hiding either alone may under-state both, so the top candidates are also tested **in pairs** and flagged when the joint drop is larger than the sum of the single drops.

### The tiers

<p align="center">
  <img src="docs/images/tiers.png" alt="Basic costs 1, Medium costs 2, Deep costs 7, counted in metric groups" width="80%">
</p>

Cost is counted in **metric groups**, not raw metrics. Logs and traces as a cost are out of scope.

---

## RCA methods

| Method | What it is |
|---|---|
| **BARO** | A published, metric-based RCA algorithm. The main method for measuring value. |
| **CorrGraph** | **My own** correlation-graph scorer, written as a second method for cross-checking. It is *not* a published tool. It is simple and mine, so it is used as a cross-check, not as a benchmark. |

Using two methods tests whether a service's value is a property of the service or only of one RCA tool.

---

## Evaluation

Planned experiments (the decision rule is written down **before** the final runs):

| ID | Question |
|---|---|
| **E1** | Ground truth: faults injected into every service, with repeats and a placebo mask. |
| **E2** | Allocation (essential): does the value-based plan beat simple rules at the same budget? |
| **E3** | Estimation: can the table be predicted for unseen services from structure? |
| **E4** | Cross-method: does a plan built with BARO hold up under CorrGraph? |
| **S1** | Stage 0: how many context fields does the parser-plus-language-model route recover, against hand-written context? |
| **E5** | Unseen system (stretch). |

**Decision gate:** the plan must beat the best simple rule by **+0.05 MRR**. If it only ties, that is what gets reported, and the contribution is then the method and the evidence, not a win.

Metrics: MRR, top-1, top-3, Avg@5, and the smallest budget that keeps 90% of full accuracy.

**Simple rules compared against** (all reported): uniform, random (averaged over seeds), highest-volume-first, fixed latency-and-CPU, structure-only (PageRank), criticality-only, and RCA-score.

---

## Data

| Source | Role | Status |
|---|---|---|
| **Testbed (V2)** | A **20-service per-process** microservice system (each service runs in its own OS process for isolated `cpu` and `mem` readings) with **5 fault types** (`cpu`, `delay`, `loss`, `mem`, `error`) injected into *every* service (6 repeats = 600 cases, `SEED = 2026`). The V1 10-service testbed ran all services in one process, so CPU and memory were not per-service. | Ported for this repository (regenerable via `backend/testbed/collector.py`, verified by SHA256 manifest) |
| **RCAEval** (MIT licence) | Public benchmark for cross-system checks. Only five services per system are faulted, which is why a testbed is also needed. | Secondary check only (375 RE1 cases; RE2/RE3 not tested) |

Every injection is logged (service, fault type, time, repeat). Repeats of one fault are never split between training and testing.

---

## Preliminary results

**No pre-registered gate (+0.05 MRR over the best simple rule) was met.**

- **V1 (10 services, shared process):** tie, +0.024 vs fixed latency-and-CPU, 95% CI [-0.005, +0.055], p_holm 0.219.
- **V2 (20 services, `SEED = 2026`):** tie. The V2 run first appeared to pass (+0.0683, p_holm 0.0009), but that was caused by a baseline implementation error (two ordering flags swapped between `fixed_latency_cpu` and `criticality_only`). It was found in an audit and corrected. Corrected result: `v2_direct_dp` 0.5105 vs `fixed_latency_cpu` 0.5115, delta -0.0010, p_holm 1.0. Both the original and corrected outputs are kept; see `DEVIATIONS_LOG.md` in the prototype repository.
- **V3 (fresh `SEED = 3026`, same generator):** the pre-registered BARO + CorrGraph blend lost to the best simple rule. Unblended BARO was not significantly different.
- **Tight budgets (26u, 36u):** point estimates favour replay, but none of 10 comparisons survive Holm correction. Exploratory only, not a result.

`SEED = 2026` and `SEED = 3026` are two seeds of one synthetic generator, not two independent systems.

---

## Status

| Component | State |
|---|---|
| Design, scope, skeleton, licence, config and test setup | Done |
| Testbed (20 per-process services, 5 fault types, injection log, collector) | Done |
| Stage 3 masked replay (per cell, placebo, pairwise, leakage checks) | Planned |
| Stage 5 allocator (DP, floors, checked against exhaustive search) | Planned |
| Stage 6 comparison against simple rules | Planned |
| Stage 4 estimation | Planned |
| Stage 0 discovery | Done |
| Stage 1 floors and Stage 2 tiers | Done |
| Stage 7 plan output, cold-start path and CLI | Planned |
| Frozen V2 results and reproduction check | Planned |

---

## Development history

Prototyped in a working repository (`optitrace-prototype`), frozen at tags:
- `protocol-v2-freeze` (`fe842a0abbdc144ce367ebdbd31afc84e5d88bb2`)
- `protocol-v2-multiprocess-freeze` (`05883a1221553a91b528d8e454e215451d9f5e64`)
- `protocol-v2-eval-freeze` (`8d3ed339cde229beb4768df4d717efd4590c6da9`)

Then ported here stage by stage with unit and integration tests. AI coding assistance was used during prototyping and porting.

---

## Planned usage

```bash
cd backend
python -m optitrace run    --config config.yaml --budget 35
python -m optitrace run    --config config.yaml --budget 35 --cold-start
python -m optitrace replay --cases data/testbed/cases --k 3
python -m optitrace eval   --budget 35
```

Stage 0 uses a **local** language model (Ollama) by default, so repository text never leaves the machine. An API model can be switched on, with a printed warning.

---

## Responsible use

- **No personal data.** RCAEval is used under its MIT licence. The testbed is built for this project.
- **The language model is read-only**, has no tools, and every extracted fact needs a source and an engineer's approval. Repository text can mislead a model, so a test file with a deliberate prompt-injection comment checks that it is ignored.
- **A wrong tier could leave a critical service under-watched.** That is why engineers confirm floors and every plan states *why*.
- Negative and tied results are reported. AI assistance is disclosed.
- Reasons are written in plain language so non-specialists can read them.

---

## Limitations

- Offline replay only. No live production injection.
- The V1 testbed ran all services in one process, so CPU and memory were not per-service.
- The testbed is built for this project and may not reflect the correlation structure of real production systems.
- Value is measured for two RCA methods, and one of them is my own. No general claim is made.
- Single-cell masking can **under-value redundant services**. Pairwise tests reduce this but do not remove it.
- Replay is an approximation of what happens when data is never collected.
- Results are preliminary until the final runs.

---

## Project layout

```
optitrace/
├── README.md
├── LICENSE
├── PROTOCOL_V2.md
├── docs/images/              figures used in this README
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── config.yaml           tier costs, budgets, engine settings
│   ├── optitrace/
│   │   ├── pipeline/         stage0 … stage7
│   │   ├── rca/              BARO wrapper, CorrGraph
│   │   ├── allocation/       knapsack (DP)
│   │   └── cli.py
│   ├── testbed/              services, fault injection, injection log, collector
│   ├── data/                 cases (gitignored)
│   ├── results/              frozen manifests and evaluation JSONs
│   └── tests/                allocator, masking, prompt-injection, leakage checks
└── frontend/                 React + Vite web UI
```

---

## References and licence

BARO and RCAEval are used under their own licences (see their repositories). All other code is written for this project. Released under the **MIT licence**.

<sub>Author: Jehan Fernando · Contact: 02jehanfernando@gmail.com · </sub>
