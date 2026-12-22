# PROTOCOL_V3 — Exploratory Feasibility Audit (Training Repeats 1–3 Only)

Status: pre-registered audit protocol, committed BEFORE any V3 audit code is executed.
Scope: Exploratory audit in `optitrace-prototype` using **ONLY repeats 1–3** (300 cases) of the frozen E20 dataset (`E20_collection_manifest.json`). Does **not** modify `PROTOCOL_V2.md`, V2 results, or any frozen tag (`protocol-v2-freeze`, `protocol-v2-multiprocess-freeze`, `protocol-v2-eval-freeze`).

---

## 1. Hard Rules & Leakage Guard

1. **Training-only data:** Only `repeat in {1, 2, 3}` (300 cases: 20 services × 5 faults × 3 repeats) may be opened, loaded, or summarised.
2. **Test-repeat seal:** Repeats `4–6` (`*_4.parquet`, `*_5.parquet`, `*_6.parquet`) must **never** be opened, loaded, or inspected. Every audit script must enforce a runtime guard (`assert case["repeat"] in (1, 2, 3)`) and a unit test (`tests/test_v3_no_test_leakage.py`) that fails if any repeat `>= 4` file is accessed.
3. **Single run, no tuning loops:** Run the audit **once** and report every result, including null or negative results where replay adds nothing over topology.
4. **V2 immutability:** `PROTOCOL_V2.md`, `E20_protocol_v2_eval.json`, and all V1/V2 frozen tags remain untouched.

---

## 2. Hybrid Allocation Rule

For each service $s$ and tier $T \in \{\text{basic}, \text{medium}, \text{deep}\}$:

$$H(s, T; \lambda) = B(s, T) + \lambda \cdot \Delta\text{DV}(s, T)$$

where:
- **$B(s, T)$ (Topology / Criticality Prior Score):**
  Derived purely from Stage 0/1 static topology (`CALL_EDGES_20` via `compute_topology_features` + `structure_prior_dv`) and declared criticality (`critical=3`, `high=2`, `medium/low=1`), scaled to tier coverage ($T \in \{\text{basic}: 1, \text{medium}: 2, \text{deep}: 7\}$ or marginal coverage fraction) so that $B(s, \text{deep}) - B(s, \text{basic})$ is on the same unit-variance / normalized scale across services. Specifically, we normalize both $B(s, T)$ and $\Delta\text{DV}(s, T)$ per tier-upgrade step (`medium - basic`, `deep - basic`) on the training fold before combining.
- **$\Delta\text{DV}(s, T)$ (Replay Evidence):**
  `DV_direct(s, T) = mean_train[ RR(hide groups outside T for s) - RR(hide all groups for s) ]`, computed via BARO on the training fold only.
- **Fitting $\lambda$ (Training Data Only):**
  $\lambda \in \{0.0, 0.25, 0.5, 1.0, 2.0, 4.0\}$ (fixed pre-declared grid, where $\lambda = 0$ recovers topology-only $B$). Fit via **3-fold leave-one-repeat-out cross-validation within repeats 1–3**:
  - Fold $k \in \{1, 2, 3\}$: estimate $\Delta\text{DV}$ on the other 2 training repeats, solve exact DP with $H(\cdot; \lambda)$ at each budget on the grid, and evaluate achieved MRR on held-out repeat $k$ (with clustered bootstrap SE across `service × fault` clusters, $n = 100$ clusters).
  - Select $\lambda^*$ maximizing mean cross-validated AUC-Budget MRR across repeats 1–3.

---

## 3. Baselines, Budget Grid, Floors & Gate

- **Baselines (all evaluated on the same CV folds within repeats 1–3):**
  1. `topology_only`: $H$ with $\lambda = 0$ (using $B$ alone).
  2. `criticality_only`: greedy upgrade by declared criticality (`critical > high > medium/low`), medium-first.
  3. `structure_only`: greedy upgrade by `structure_prior_dv`, medium-first.
  4. `fixed_latency_cpu`: upgrade `basic -> medium` (`latency + cpu`) across all services first, then `medium -> deep`.
  5. `uniform`: round-robin upgrade across services.
  6. `v2_direct_dp`: pure replay evidence ($\Delta\text{DV}$ only, no $B$ prior).
- **Budget grid:** `[62, 78, 93, 109, 124]` (`max = 140u`).
- **Primary floor scenario (unchanged from V2):** `58u` mandatory floors (`5 × deep + 8 × medium + 7 × basic`).
- **Sensitivity floor scenarios (declared now, reported as sensitivity only):**
  1. `critical_only_50u`: 5 critical services keep `deep` (`7u` each = `35u`), remaining 15 services set to `basic` (`1u` each = `15u`; total floor = `50u`, free = `90u`).
  2. `uniform_basic_20u`: all 20 services set to `basic` (`1u` floor; total floor = `20u`, free = `120u`), using the same relative budget grid fractions `floor + round(f * (140 - floor))` for `f in {2/37, 9/37, 16/37, 23/37, 30/37}`.
- **Decision gate (unchanged):** `+0.05` MRR over the best simple rule (with clustered-bootstrap CI excluding zero on confirmatory data).

---

## 4. Audit Questions (Training Repeats 1–3 Only)

- **a) Topology vs. replay:** Does replay $\Delta\text{DV}(s, \text{deep})$ rank services differently from topology/criticality $B(s, \text{deep})$ beyond repeat-to-repeat noise (Spearman $\rho$, Kendall $\tau$, and split-half repeat reliability across repeats 1–3)?
- **b) Hybrid simulation:** Does $H = B + \lambda \cdot \Delta\text{DV}$ beat `topology_only` and the best simple rule under 3-fold CV within repeats 1–3?
- **c) Confidence calibration:** Can unreliable replay measurements be flagged using BARO vs. CorrGraph rank/DV disagreement and repeat-to-repeat variance across repeats 1–3?
- **d) Floor scenarios:** Does loosening floors (`critical_only_50u`, `uniform_basic_20u`) change whether replay adds value over topology/simple rules?
- **e) EXPLORATORY ONLY (*possibly outside proposal scope, pending supervisor approval*):** Could replay be skipped safely for services where topology and replay agree? Kept strictly out of the main pipeline.

---

## 5. Fresh-Data Plan (If Audit Warrants Confirmatory Run)

A confirmatory V3 run is only worth running if the audit shows **both**:
1. Replay $\Delta\text{DV}$ exhibits non-trivial repeat-to-repeat stability and signal beyond $B$, **and**
2. Hybrid $H$ (or a declared floor regime) shows a meaningful CV gain approaching or exceeding the `+0.05 MRR` gate over the best simple rule.

If warranted, fresh confirmatory data will be generated **after** freezing a confirmatory protocol using `testbed/harness.py` with **new random seeds** (e.g., `SEED=3026`), and either a larger/modified service topology or expanded fault generator, with fresh train and test repeats kept strictly separated.
