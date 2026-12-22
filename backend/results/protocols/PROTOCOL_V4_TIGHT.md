# PROTOCOL_V4_TIGHT — Arm A: Tight-Budget Evaluation on Fresh SEED = 4026

Status: pre-registered protocol, committed **BEFORE** generating `SEED = 4026` data or running any Arm B CV.
Provenance note: This is the **4th run on this generator** (`SEED = 4026`). The hypothesis below was motivated by earlier exploratory looks at `SEED = 2026` (V3 audit) and `SEED = 3026` (V3 confirmatory), where `v2_direct_dp` showed positive point estimates at `26u` and `36u` under `uniform_basic_20u` (though 0/10 comparisons survived Holm correction in `E20_v3_tight_budget_cis.json`).

---

## 1. Dataset & Split (Fresh SEED = 4026)
- **Generator:** `testbed/harness.py` + `feasibility/e_v2_20svc_collect.py` (unchanged generator, `SEED = 4026`, `data/results_v4/`).
- **Size:** 20 services × 5 fault types (`cpu`, `delay`, `loss`, `mem`, `error`) × 6 repeats = **600 cases**.
- **Split:** Repeats `1–3` (300 cases) = train (used to measure `DV_direct` and `incident_count`); Repeats `4–6` (300 cases) = held-out test (evaluated once).

---

## 2. Floor Scenario, Budget List & Metric
- **Floor scenario:** `uniform_basic_20u` (`basic = 1u` floor for all 20 services; total floor = `20u`).
- **Exact budget list:** **`[26, 31, 36]`** (`18.6%`, `22.1%`, `25.7%` of `140u` max).
- **Primary metric:** AUC-Budget MRR over `[26, 31, 36]` (`np.trapezoid(..., [26, 31, 36]) / 10`).

---

## 3. Method & Comparators
- **Candidate method:** `v2_direct_dp` (BARO-only direct tier replay `DV_direct(s, T)` measured on `SEED = 4026` train repeats `1–3`, solved via exact DP `solve_exact_dp`).
- **Comparators (all evaluated on the same test repeats `4–6`):**
  1. `structure_only_stage0` (Stage 0 extracted topology, 85% edge recall, `SEED = 4026`)
  2. `criticality_only_stage0` (Stage 0 extracted criticality, 15% noise, `SEED = 4026`)
  3. `incident_count_only` (train repeats `1–3` shift frequency)
  4. `fixed_latency_cpu` (corrected definition: `prefer_medium_first=True`)
  5. `uniform` (round-robin upgrade)
  6. `structure_only_oracle` (full `CALL_EDGES_20` graph — **always included**)

---

## 4. Decision Gate & Multiple-Comparison Correction
- **Gate:** `v2_direct_dp` must beat the best realistic simple rule (best of 1–5) by **`>= +0.05` AUC-Budget MRR** over `[26, 31, 36]`, with 95% clustered-bootstrap CI (`N_BOOT = 3000`, `service × fault` clusters, `100` clusters) excluding zero and **Holm-corrected `p_holm < 0.05`** across all 6 comparators (1–6).
- **Run-once rule:** Run once on `SEED = 4026` and report all 6 comparisons, including failures.
