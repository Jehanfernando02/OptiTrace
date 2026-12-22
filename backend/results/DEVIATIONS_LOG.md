# OptiTrace — Deviations Log
*Pre-registered baselines and budgets vs what was actually run.*
*All deviations are recorded here with dates and reasons, per pre-registration requirement.*

---

## Deviation 1 — Metric-Group Name Normalization Bug Fix
**Date found:** 2026-11-29  
**Type:** Bug fix (post-hoc, found while investigating why results were poor)  
**What changed:** `aggregate_service_dvs()` in `stage3_replay.py` was looking up canonical group names (`latency_p50`, `latency_p90`, `memory`) but the CSV file uses parquet suffixes (`latency-50`, `latency-90`, `mem`). Three of seven metric groups were silently read as 0.0.  
**Effect:** Pre-fix measured DVs were systematically underestimated, especially for strong groups (`menu-service latency-90 = +0.027`, `payment-service latency-90 = +0.014` were both zero).  
**Labelling:** This fix is **post-hoc** (found because results were poor, not planned in advance). All results using the fixed normalization are labelled V2. The original E2 results using the broken normalization are preserved in `E2_real_replayed_baselines.json` and labelled V1.

---

## Deviation 2 — Budget Points Changed from Pre-Registration
**Date:** 2026-11-29  
**Type:** Post-hoc exclusion of infeasible budgets  
**Pre-registered budgets:** 20% (14u), 35% (25u), 50% (35u), 70% (49u)  
**Budgets used in V2 experiments:** 35u, 42u, 49u, 56u, 63u  
**Reason:** Mandatory Stage 1 safety floors sum to **33u** (3 services × 7u Deep + 5 services × 2u Medium + 2 services × 1u Basic). At 14u and 25u, the floor cost alone exceeds the budget. Every allocation strategy falls back to the identical floor plan. Comparing methods at these budgets is uninformative — it cannot distinguish any method from any other.  
**How treated:** 20% and 35% budgets are **excluded from primary results** as infeasible. This is documented here as a post-hoc exclusion. 50% (35u) is the first feasible budget and remains in the analysis. The minimum budget for meaningful comparison is 35u.  
**Citation required in dissertation:** "Pre-registered budgets of 20% and 35% were post-hoc excluded because the mandatory monitoring floors (33u) exceeded both, making all allocation strategies degenerate. This is a pre-registration deviation."

---

## Deviation 3 — New Methods Added After Seeing Regret Gap
**Date:** 2026-11-29  
**Type:** Post-hoc method additions  
**What changed:** After observing a regret gap at 56u–63u caused by strict CI-shrinkage zeroing `user-service` and leaving 4u unspent, two new variants were added:
  - `optitrace_noise_shrunk` — strict 95% CI-gating (pre-registered in `prereg.md` 2026-10-26, so implementing it was completing pre-registered work, not a new addition)
  - `optitrace_shrunk_tiebreak` — noise-shrunk DV + small dynamic Stage 0 topology tie-breaker to prevent leaving budget unspent  
**Labelling:** `optitrace_noise_shrunk` is **confirmatory** (pre-registered). `optitrace_shrunk_tiebreak` is **exploratory** (designed after seeing results). Both are reported, clearly labelled, alongside the primary `optitrace_dp` method.

---

## Deviation 4 — Bootstrap Resampled Incidents, Not Clusters (Corrected)
**Date found:** 2026-11-30  
**Type:** Statistical methodology error (corrected)  
**What was done in `E_ablation_and_stats.json`:** Paired bootstrap resampled individual incident rows. Incidents from the same (target_service, fault_type) cluster are correlated (repeats of the same fault scenario). Resampling rows as if independent produces artificially narrow CIs.  
**Correction:** `E_clustered_bootstrap_holm.py` resamples **unique (target_service × fault_type) clusters** with replacement, then pools all repeats within drawn clusters. This is the correct procedure for correlated data.  
**Effect on conclusions:** CIs become wider under clustered resampling. Any results that appeared significant under the independent-incident bootstrap should be treated as exploratory until the clustered results are computed.

---

## Deviation 5 — Multiple Comparisons Not Corrected in Initial Report
**Date:** 2026-11-30  
**Type:** Statistical methodology (corrected)  
**What was done:** `E_ablation_and_stats.json` reported raw p-values for 6+ comparisons without correction.  
**Correction:** `E_clustered_bootstrap_holm.py` applies **Holm-Bonferroni step-down correction** across the full family of comparisons within each scope. The pre-registered primary comparison (OptiTrace DP vs fixed_latency_cpu) is tested first; all others are exploratory.

---

## Summary Table

| Deviation | Type | Effect on results | Labelling |
|---|---|---|---|
| Metric-group bug fix | Post-hoc bug fix | Increases measured DVs for 3 of 7 groups | V1 (broken) vs V2 (fixed) |
| Budget exclusion (20%, 35%) | Post-hoc exclusion | Makes primary comparison feasible | Documented here |
| New methods (shrunk_tiebreak) | Post-hoc addition | Closes regret gap at high budgets | Exploratory |
| Bootstrap clusters (not rows) | Methodology correction | Wider, more honest CIs | Corrected in E_clustered_bootstrap_holm.json |
| Holm correction | Methodology correction | Lowers significance of exploratory comparisons | Applied in E_clustered_bootstrap_holm.json |
| Replay-gap v1 | Methodology correction | v1 used all 300 cases for predictions (test leakage) and counted the floor's value as gain; additivity looked good (26/40 accepted) | Corrected: train-only predictions, gain over floor; now 1/40 accepted, surrogate under-predicts. v1 kept as E_plan_replay_gap_v1_leaky.json |
| Mask-scheme v1 | Bug fix (post-hoc) | v1 scored the masked service, not the culprit; null control failed at 0.42 | Fixed, re-run on 90 cases; v1 kept as E_mask_schemes_v1_buggy.json. Null relative criterion (ratio<=0.25) is post hoc |
| Scope A as primary evaluation | OPEN | Not established whether this was decided before results | Without prior git history (repo initialized 2026-12-04), Scope A pre-registration timing cannot be verified from commit timestamps |
| Harness parameterisation | Design deviation (pre-V2) | `testbed/harness.py` parameterised for service count and topology (`services_config`, `call_edges`) so 20-service V2 system can run; bit-identical 10-service regeneration infeasible due to live `psutil`/HTTP timing | Pre-change commit `e5f9f73d25c6f0bf3fc12aaf7c1e4761cea9b81b` (tag `protocol-v2-pre-harness-change`); 10-service equivalence tolerance fixed in `PROTOCOL_V2.md` |
| Multiprocess testbed (V2) | Generator fix (pre-V2) | V1 shared one Python `psutil.Process()` across all service threads (`cpu`/`mem` were not per-service); 10-service equivalence check failed (`E1_verify_10svc_manifest.json`: `cpu` `40.6%` diff, `ρ=0.1758`) | Each service now runs in its own OS process (`subprocess.Popen`) for per-service `cpu`/`mem`; V2 is not directly comparable to V1; V1 stays as earlier record; 5-repeat equivalence rerun cancelled |
| V2 claim retraction sweep | Documentation correction (2026-12-07) | Searched both repos and summaries for the retracted V2 claim (+0.0683, "H3 passed", "beats fixed_latency_cpu"). No live claim remained in code or repo docs. Fixed: erratum appended to `PROTOCOL_V3_CONFIRMATORY.md` (its Section 1 mislabelled 0.5115 as `criticality_only`; original text left unchanged); superseded banner added to `OPTITRACE_STATUS.md`; Preliminary results section added to the new-repo README (uncommitted there) | No experiments run |
| 4th generator run (`SEED=4026`): Arm A (`PROTOCOL_V4_TIGHT.md`) & Arm B (`PROTOCOL_ML.md`) | Pre-registered confirmatory (`protocol-v4-ml-eval`) | Single fresh `SEED=4026` 600-case collection (`shift=0.9917`, `reset=1.0`). Arm A (`uniform_basic_20u`, `[26,31,36]`): `v2_direct_dp` (`0.4260`) vs `criticality_only_stage0` (`0.3799`) `+0.0461` (CI `[-0.0190, 0.1107]`, `p_holm=0.4998`; 0/6 Holm-significant, gate not met). Arm B (`RandomForestRegressor` frozen from `SEED=2026` repeats 1–3 CV): mean `ρ=0.7670` (behind `lookup_table` `0.7488–0.8145`), mean `delta_auc=+0.0035` vs `lookup_table` (CI spans zero at all 30/50/70% fractions, `p_holm>=0.4959`; `EXCLUDE_ML_NEGATIVE_RESULT`) | Both arms failed their pre-registered gates; ML excluded from Stage 4; no further experiments |
| V2 `fixed_latency_cpu` baseline swap | Post-hoc bug fix (`protocol-baseline-audit`) | `feasibility/e_v2_20svc_eval.py` lines 247–249 swapped `prefer_medium_first` between `fixed_latency_cpu` (`False`) and `criticality_only` (`True`), reversing V1 (`e_ablation_and_stats.py` lines 290–292). Original `E20_protocol_v2_eval_v2_original_buggy_baseline.json` had `fixed_latency_cpu=0.4421` and H3 `+0.0683` (`p_holm=0.0009`). Corrected `E20_protocol_v2_eval.json` has `fixed_latency_cpu=0.5115`, `criticality_only=0.4421`, and H3 `-0.0010` (`CI [-0.0165, 0.0126]`, `p_holm=1.0000`, `gate_plus_0.05_met=False`) | Both original and corrected V2 JSONs preserved side by side; V3 (`SEED=3026`) already used `prefer_medium_first=True` for `fixed_latency_cpu` |

---

*This log is part of the OptiTrace research record. All deviations are reported honestly and labelled confirmatory or exploratory.*
