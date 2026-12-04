# PROTOCOL_V2 — Direct Tier-Replay DP (PROPOSED, NOT YET RUN ON FRESH DATA)

Status: draft, to be committed and frozen BEFORE any fresh data is generated. Frozen with the main protocol on 15 Jan.
Last edited 2026-12-04. Nothing below has been confirmed; "expected" statements are hypotheses.

## Why this exists
V1 result: the additive DP ties the best simple rule (gate +0.05 MRR not met; +0.024, CI [-0.005, +0.055], p_holm 0.219).
Train-only diagnostics (`E_within_service_group_pairs.json`): the sum of single-group DVs across services is 0.1076, whole-service
masking gives 0.4333, and `latency|latency_p90` shows Holm-significant overlap (p_holm 0.007). The replay-gap check
(`E_plan_replay_gap.json`) found the additive surrogate under-predicts gain at most budgets but ranks plans acceptably at 3 of 4.
Between-service pairwise interaction was small (0/45 Holm-significant). Overlap between groups inside a service is a
*hypothesis* for the under-prediction, not a confirmed cause.

## Pre-check already done (train repeats 1-5 only): does direct tier replay change the chosen plan?
`E_direct_vs_summed_plans.json`: with the 33u floors, the plan chosen from direct tier values is **identical** to the plan chosen from
summed single-group values at **all 5 feasible budgets (35, 42, 49, 56, 63u)**; both plans have the same value under both tables.
Direct tier values are non-monotone (deep < medium) for api-gateway, order-service and notification-service, but floors force
deep on the first two and the budget leaves no room to exploit the rest.
**Consequence recorded before fresh data:** on the 10-service system with these floors, direct tier replay is expected to change *no plans*,
so H3 below is expected to show *no difference* from V1 there. The fresh larger system is the only place a difference can appear.

## Data rules (hard)
1. E1 repeats 6-10 and all of E6 (testbed2) are spent. They may not be used to fit, tune, select or confirm any V2 method.
2. All value tables (summed and direct) are estimated from train data only; evaluation data is never touched by estimation.
3. **Primary confirmatory test: fresh simulated data**, ~20 services, 5-6 fault types, every service can be faulted, generated
   *after this file is committed*, new seeds, **generator code unchanged** (record the git hash of `testbed/harness.py`; any code change
   needed to reach 20 services or the extra fault types is a logged deviation). Fresh train repeats and fresh test repeats are generated
   together, test repeats are not inspected before the run.
4. **RCAEval RE1 is a secondary, limited-coverage check only.** Each RCAEval system faults only ~5 services, so measured value can win by
   learning which services get faulted. That is a dataset quirk, not evidence the method works. Report it only with this caveat and never as the headline.
5. `tests/test_no_test_leakage.py` must cover every new script.


## 20-Service System Specification (fixed before fresh data)
10 existing QuickBite services + 10 services & call edges drawn from Online Boutique and Sock Shop:
- **Critical (floor = deep, 7u) × 5 (35u):** `api-gateway`, `order-service`, `payment-service` (QuickBite); `checkout-service` (Online Boutique); `edge-router` (Sock Shop).
- **High (floor = medium, 2u) × 8 (16u):** `restaurant-service`, `user-service`, `delivery-service`, `rider-service`, `analytics-service` (QuickBite); `cart-service`, `catalogue-service`, `shipping-service` (Online Boutique / Sock Shop).
- **Medium/Low (floor = basic, 1u) × 7 (7u):** `menu-service`, `notification-service` (QuickBite); `currency-service`, `recommendation-service`, `ad-service`, `email-service` (Online Boutique); `queue-master` (Sock Shop).
- **Added call edges:** `edge-router -> api-gateway`, `api-gateway -> checkout-service`, `api-gateway -> cart-service`, `api-gateway -> catalogue-service`, `api-gateway -> recommendation-service`, `api-gateway -> ad-service`, `checkout-service -> order-service`, `checkout-service -> payment-service`, `checkout-service -> cart-service`, `checkout-service -> currency-service`, `checkout-service -> shipping-service`, `order-service -> cart-service`, `order-service -> shipping-service`, `order-service -> queue-master`, `menu-service -> catalogue-service`, `recommendation-service -> catalogue-service`, `payment-service -> currency-service`, `shipping-service -> delivery-service`, `queue-master -> shipping-service`, `notification-service -> email-service`.

## Free Budget & Budget Grid for the 20-Service System (computed from topology + floor policy only)
- **Max possible budget:** 20 × 7u = **140u**
- **Mandatory floor cost:** 5×7u + 8×2u + 7×1u = **58u** (41.4% of max)
- **Free budget above floors:** 140u − 58u = **82u** (58.6% of max)
- **Budget grid as fractions of the free budget** (fixed V1 fractions `f ∈ {2/37, 9/37, 16/37, 23/37, 30/37}` of `free = 82u`):
  - `f = 2/37` (5.4% of free = +4u): **62u**
  - `f = 9/37` (24.3% of free = +20u): **78u**
  - `f = 16/37` (43.2% of free = +35u): **93u**
  - `f = 23/37` (62.2% of free = +51u): **109u**
  - `f = 30/37` (81.1% of free = +66u): **124u**

## Design parameters fixed now (not to be changed after seeing results)
- **Floors:** Stage 1 floors stay. Policy: criticality critical -> deep, high -> medium, otherwise basic. Criticality labels come from the
  system's declared truth file, written before data generation. For testbed2 this is the existing 33u floor set.
- **Budget grid:** keep V1's relative grid. With `max = n_services*7u` and `floor` the total floor cost, budgets are
  `floor + round(f * (max - floor))` for `f` in {2/37, 9/37, 16/37, 23/37, 30/37} (equals 35, 42, 49, 56, 63u on testbed2).
  Budgets below the floor are reported as infeasible, not evaluated. The number of feasible plans per budget is reported.
- **Cost metric:** minimum budget at which a method reaches **>= 90%** of full-telemetry MRR (not 95%, as in the proposal). Reported per method.
- **Direct tier value:** `DV_direct(s, T) = mean_train[ RR(hide groups outside T for s) - RR(hide all groups for s) ]`, T in {basic, medium, deep}.
  Tier group sets from Stage 2 (`TIER_GROUPS`). No shrinkage, no thresholds, no tuned parameters.
- **Allocator:** the same exact DP with floors. RCA engine BARO. Primary metric AUC-Budget MRR, plus the 90% cost metric.
- **Comparators (fixed):** fixed_latency_cpu (pre-fixed primary baseline), uniform, criticality_only, V1 summed-value DP. Same plans-per-budget rules for all.

## Hypotheses and decision rules (fresh data only)
- H1 (calibration): direct tier values predict the measured gain of plans better than summed values (smaller median |relative error|, paired across plans, clustered-bootstrap CI excluding zero).
- H2 (ranking): Spearman rho between predicted value and measured MRR across plans is not lower than for summed values at any budget.
- H3 (allocation): direct-tier DP versus fixed_latency_cpu, AUC-Budget difference, clustered bootstrap (clusters = service x fault type). Gate unchanged: +0.05 MRR with the CI excluding zero.
- H4 (cost): direct-tier DP reaches 90% of full-telemetry MRR at a lower budget than fixed_latency_cpu (report the difference with a bootstrap CI; exploratory).
- Holm correction over H1-H3. H4 and the RCAEval check are exploratory.
- If H3 does not meet the gate, the contribution stays as in V1 (method, measurement instrument, honest quantification). No further tuning rounds.

## Pre-declared limits
- Primary evidence is a simulated system. Claims are about the simulation unless a containerised run is added.
- Pairwise and within-service-pair interactions only; higher-order interaction untested.
- Explanations such as "testbed2 favoured the fixed rule" or "the fixed rule misses memory/disk on real data" are untested hypotheses.

## Stage 0 model reporting
Report every model tried, not only the best. So far: `gemma3:270m` (JSON ok 0.70/0.89/1.00 on Online Boutique/Sock Shop/Robot Shop; misclassified
paymentservice on clean Online Boutique). 3B-class models are added to the same table, with parsers-only and rules reported separately.

## Generator Change & V1 Non-Comparability (written before any V2 run)
- **V2 uses a changed generator** (`testbed/harness.py` running **each service in its own OS process** via `subprocess.Popen`,
  so `cpu` and `mem` are measured per process) and **is not directly comparable to V1**.
- **V1 results stay as the earlier record.** The 10-service equivalence check (`E1_verify_10svc_manifest.json`, commit
  `fe842a0`) failed (`cpu` median `40.6%` diff, `Spearman ρ = 0.1758`) because V1 ran all 10 service threads in one
  shared Python process (`psutil.Process()`). The 5-repeat 10-service equivalence rerun is cancelled.
- **20-service collection design (fixed before running):** 20 services × 5 fault types (`cpu`, `delay`, `loss`, `mem`,
  `error`) × 6 repeats = **600 cases** (`SEED = 2026`, sequential). Repeats 1–3 (300 cases) = train; repeats 4–6 (300 cases) = held-out test.

## Per-Service Process Sanity Rule (must pass BEFORE generating 20-service data)
On a 3-case sequential sanity run (injecting `cpu=1.0` on `payment-service`, `menu-service`, `cart-service` across all 20
running service processes), ALL four conditions must pass; if any fails, STOP and report (do not tweak and retry silently):
1. **Distinct per-service `mem` at baseline:** across the 20 services during pre-fault baseline, `std(mem) > 0.01 MB` and `n_unique(mem) >= 5`.
2. **Distinct per-service `cpu` at baseline:** across the 20 services during pre-fault baseline traffic, `std(cpu) > 0.1`.
3. **Faulted service shifts:** the faulted service reaches `cpu >= 75.0` and `max_robust_z >= 3.0` on **3/3** cases.
4. **No cross-service `cpu` bleed:** **0%** of the 19 non-faulted services reach `cpu >= 75.0` or `|mean_fault(cpu) - mean_pre(cpu)| >= 10.0`.

## Deviations
None yet. Any departure from this file gets an entry in `data/results/DEVIATIONS_LOG.md`.
