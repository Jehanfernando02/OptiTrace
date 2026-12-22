# PROTOCOL_ML — Arm B: Stage 4 Learned-Estimator Study (Pre-Registered)

Status: pre-registered protocol, committed **BEFORE** any grouped CV on `SEED = 2026` repeats `1–3` or any `SEED = 4026` collection.
Scope: Evaluates whether a structure-based ML estimator can impute unmeasured Stage 4 `DV_direct` cells well enough to reduce replay cost without losing plan quality. Run on the **4th run on this generator** (`SEED = 4026`, shared with `PROTOCOL_V4_TIGHT.md`).

---

## 1. Target & Features
- **Target:** `DV_direct(s, T, f)` from BARO replay — direct tier diagnostic value for each `(service s, tier T, fault_type f)` (`T in {basic, medium, deep}`, `f in {cpu, delay, loss, mem, error}`), where `DV_direct(s, T, f) = mean[ RR(keep T for s) - RR(hide all for s) ]` over cases of fault type `f`.
- **Features (structural only + tier + fault_type, no telemetry leakage):**
  - `in_degree`: number of incoming call edges in `CALL_EDGES_20`
  - `out_degree`: number of outgoing call edges in `CALL_EDGES_20`
  - `pagerank`: PageRank centrality on the directed `CALL_EDGES_20` graph
  - `depth`: BFS shortest-path depth from entry roots (`in_degree == 0`)
  - `service_type`: categorical service role (`gateway`, `core_transaction`, `catalog_inventory`, `fulfillment_delivery`, `support_async`)
  - `tier`: categorical (`basic`, `medium`, `deep`)
  - `fault_type`: categorical (`cpu`, `delay`, `loss`, `mem`, `error`)

---

## 2. Candidate Models & Baselines
- **Candidate ML models (`scikit-learn`):**
  1. `Ridge` (one-hot categoricals + standardized numerics, `alpha in {0.1, 1.0, 10.0, 100.0}`)
  2. `RandomForestRegressor` (`n_estimators in {100, 300}`, `max_depth in {3, 5, None}`, `min_samples_leaf in {2, 5}`)
  3. `ExtraTreesRegressor` (`n_estimators in {100, 300}`, `max_depth in {3, 5, None}`, `min_samples_leaf in {2, 5}`)
  4. `HistGradientBoostingRegressor` (`max_iter in {50, 100}`, `max_depth in {2, 4}`, `learning_rate in {0.05, 0.1}`)
- **Baselines to beat:**
  1. `lookup_table`: mean `DV_direct` per `(fault_type, tier)` computed on the measured training services only.
  2. `structure_only`: Stage 4 linear `structure_prior_dv(s, features)` (replicated across fault types).
  3. `global_mean`: mean `DV_direct` per `tier` across all measured training services/faults.

---

## 3. Splits, CV & Freezing Rule (No Leakage)
- **CV data:** `SEED = 2026` **repeats `1–3` ONLY** (300 cases). Repeats `4–6` of `SEED = 2026` and all of `SEED = 3026` are **never** touched.
- **Grouped CV:** 5-fold `GroupKFold` grouped by `service` (4 services held out per fold across all 5 fault types × 3 tiers = 60 held-out cells per fold, never splitting repeats or `(service × fault)` clusters).
- **Selection & freeze:** Choose the single best `(model, hyperparameters)` pair maximizing mean held-out fold **Spearman $\rho$** (tie-broken by lower RMSE) on `SEED = 2026` repeats `1–3`, then **freeze** the model class, features, and hyperparameters in git (`tag: protocol-ml-cv-freeze`) before collecting `SEED = 4026`.

---

## 4. Final Test on Fresh SEED = 4026 (Run Once)
- **Train split (`SEED = 4026` repeats `1–3`):** measure `DV_direct(s, T, f)` via BARO.
- **Partial-measurement simulation (`m in {30%, 50%, 70%}` of services measured):**
  - Randomly sample `m` of the 20 services (`6`, `10`, `14` services; fixed `SEED = 4026`) as "measured"; the remaining `1 - m` services are "unmeasured".
  - Fit the frozen ML estimator (and `lookup_table` / `global_mean`) on the measured services' `(s, T, f)` DVs; predict DVs for the unmeasured services; average across the 5 fault types to obtain each service's tier-value table `DV(s, T)` (with measured services keeping their measured `DV_direct`).
  - Solve exact DP (`solve_exact_dp`) under `uniform_basic_20u` (`[26, 36, 49, 62, 78]`) and `primary_58u` (`[62, 78, 93, 109, 124]`), and evaluate achieved AUC-Budget MRR on `SEED = 4026` **held-out test repeats `4–6`** (300 cases), comparing against the `100%`-measured `v2_direct_dp` plan and against `lookup_table`, `structure_only`, and `global_mean`.
- **Rank metric:** Out-of-sample Spearman $\rho$ between predicted and measured `DV_direct(s, T, f)` on the unmeasured services (at `30%, 50%, 70%`).

---

## 5. Pre-Registered Numeric Pass Margin
The frozen ML estimator is **kept** in OptiTrace **only if BOTH** hold on `SEED = 4026` test repeats `4–6`:
1. **Plan quality:** Under `uniform_basic_20u`, the ML-imputed plan beats `lookup_table` by **at least `+0.020` AUC-Budget MRR** (`delta_auc >= +0.020`) averaged across `{30%, 50%, 70%}` measured cells (or at any single fraction with Holm-corrected `p_holm < 0.05` across the 3 fractions), with 95% clustered-bootstrap CI (`N_BOOT = 3000`, `service × fault` clusters) excluding zero.
2. **Rank agreement:** Mean out-of-sample Spearman $\rho \ge +0.30$ against measured `DV_direct`.

Otherwise, the ML estimator is **excluded** and reported as a negative result.
