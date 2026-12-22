# PROTOCOL_V3_CONFIRMATORY — Modified Replication on Fresh Data (Pre-Registered)

Status: pre-registered confirmatory protocol, committed **BEFORE** generating any `SEED = 3026` data.
Scope: Modified replication in `optitrace-prototype` informed by V2 (`E20_protocol_v2_eval.json`) and the V3 training-only audit (`E20_v3_feasibility_audit.json`, tag `protocol-v3-audit`). Does **not** modify `PROTOCOL_V2.md`, V2 results, or any frozen V1/V2/audit tag.

---

## 1. Disclosure of Motivation (Modified Replication)
In V2 (`58u` floors, oracle `CALL_EDGES_20`, BARO-only DV), `v2_direct_dp` (`0.5105` MRR) tied `structure_only` (`0.5104`) and `criticality_only` (`0.5115`). In the training-only V3 audit, BARO and CorrGraph disagreed negatively ($\rho = -0.3023$), `58u` floors constrained 41.4% of max budget, and replay only separated from `fixed_latency_cpu` at the tightest light-floor budget (`26u`: `0.3663` vs `0.2989`).

This confirmatory V3 run tests four pre-registered improvements together on **completely fresh data (`SEED = 3026`)**, run **once** with no post-hoc tuning.

---

## 2. Fresh Data Generation (Unchanged Generator, New Seed)
- **Generator:** `testbed/harness.py` (per-process OS isolation) + `feasibility/e_v2_20svc_collect.py` (generator logic unchanged; parameterized output path and seed).
- **Seed:** `SEED = 3026` (distinct from V2 `SEED = 2026`).
- **Size:** 20 services × 5 fault types (`cpu`, `delay`, `loss`, `mem`, `error`) × 6 repeats = **600 cases**.
- **Split:** Repeats `1–3` (300 cases) = train; Repeats `4–6` (300 cases) = held-out test (never inspected before evaluation).
- **Pre-condition:** Per-process sanity check must pass before collection.

---

## 3. Pre-Registered V3 Changes (Ideas 1, 2, 3, 5)

1. **Idea 1 — Realistic Stage 0 Topology (`structure_only_stage0`, `criticality_only_stage0`):**
   In real use, baselines do not have the oracle `CALL_EDGES_20` graph; they rely on Stage 0's extracted graph/criticality (empirical recovery ~84–90% from `E_stage0_multirepo.json`). We construct the Stage 0 extracted graph deterministically (`SEED = 3026`) with 85% edge recall and 15% criticality noise. **Both** Stage 0 realistic baselines and **Oracle** (`structure_only_oracle`, `criticality_only_oracle`) are evaluated and reported.
2. **Idea 2 — Tight-Budget & Light-Floor Regimes:**
   - **Primary V3 regime (`uniform_basic_20u`):** all 20 services have `basic = 1u` floor (`20u` total floor); tight-to-moderate budget grid **`[26, 36, 49, 62, 78]`** (`18.6%` to `55.7%` of `140u` max).
   - **Secondary regime (`critical_only_50u`):** 5 critical services at `deep = 7u`, 15 others at `basic = 1u` (`50u` floor); grid **`[55, 65, 78, 93, 109]`**.
   - **V2 reference regime (`primary_58u`):** unchanged `58u` floors; grid **`[62, 78, 93, 109, 124]`** (reported for transparency).
3. **Idea 3 — Robust Multi-Tool Value Measure (`v3_robust_dp`):**
   Combines BARO and CorrGraph marginal direct tier values measured on train repeats `1–3`:
   $$\text{DV}_{\text{robust}}(s, T) = 0.5 \cdot z\big(\text{DV}_{\text{baro}}(s, T) - \text{DV}_{\text{baro}}(s, \text{basic})\big) + 0.5 \cdot z\big(\text{DV}_{\text{corrgraph}}(s, T) - \text{DV}_{\text{corrgraph}}(s, \text{basic})\big)$$
   with `basic = 0.0`. `v2_direct_dp` (BARO-only) is also reported.
4. **Idea 5 — Industry Baselines (alongside `structure_only`):**
   - `incident_count_only`: greedy upgrade by historical incident/shift count in train repeats `1–3`.
   - `fixed_latency_cpu`, `uniform`, `criticality_only_stage0`, `criticality_only_oracle`, `structure_only_stage0`, `structure_only_oracle`.

---

## 4. Hypotheses & Gate
- **H1 (Primary V3 — `uniform_basic_20u`):** `v3_robust_dp` vs best realistic simple rule (best of `structure_only_stage0`, `criticality_only_stage0`, `incident_count_only`, `fixed_latency_cpu`, `uniform`) on AUC-Budget MRR across `[26, 36, 49, 62, 78]`. Gate: **`+0.05` MRR** with 95% clustered-bootstrap CI (`N_BOOT = 3000`, `service × fault` clusters) excluding zero.
- **H2 (Oracle Check — `uniform_basic_20u`):** `v3_robust_dp` vs `structure_only_oracle` (AUC-Budget MRR + 95% CI).
- **H3 (90%-Accuracy Cost Metric):** minimum budget reaching $\ge 90\%$ of full-telemetry MRR (`v3_robust_dp` vs `fixed_latency_cpu` and `structure_only_stage0`).
- Holm correction over H1–H2; H3 and secondary floor regimes (`critical_only_50u`, `primary_58u`) reported in full.

---

## 5. Run-Once Rule
Run `e_v3_confirmatory_eval.py` **once** after `SEED = 3026` data collection finishes. Report every result honestly regardless of outcome.

---

## Erratum (added 2026-12-07, after `protocol-baseline-audit`; original text above is unchanged)

Section 1 states that in V2 `v2_direct_dp` (0.5105) "tied `structure_only` (0.5104) and `criticality_only` (0.5115)". That sentence used the V2 output produced with swapped `prefer_medium_first` flags. In the corrected V2 output the 0.5115 belongs to `fixed_latency_cpu`, and `criticality_only` scores 0.4421. The corrected V2 H3 result is delta -0.0010 (p_holm 1.0), a tie. See `data/results/DEVIATIONS_LOG.md`. The V3 confirmatory script was not affected: it already used `prefer_medium_first=True` for `fixed_latency_cpu`.
