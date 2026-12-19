"""Stage 3: counterfactual masked replay to measure telemetry diagnostic value."""
import random
import time
import warnings
import pandas as pd

from optitrace.common.data_io import _pre_fault_mean, cell_of
from optitrace.common.metrics import norm_group
from optitrace.pipeline.stage2_tiers import METRIC_GROUPS, TIER_GROUPS, TIER_NAMES
from optitrace.rca.engines import run_baro, run_corrgraph


def _cell_columns(df, service, group):
    """Return all metric columns in *df* belonging to *(service, canonical_group)*."""
    target = norm_group(group)
    return [c for c in df.columns if c != "time" and cell_of(c) == (service, target)]


def _apply_mask(df, service, groups, inject_step):
    """Replace *(service, groups)* columns with their pre-fault mean (returns a copy)."""
    masked = df.copy()
    cols = []
    for g in groups:
        cols.extend(_cell_columns(df, service, g))
    if not cols:
        warnings.warn(f"No columns found for service={service!r}, groups={groups}", stacklevel=2)
        return masked
    for col in cols:
        masked[col] = _pre_fault_mean(df, col, inject_step)
    return masked


def _mrr_for_ranking(ranking, true_root):
    """Reciprocal rank (1/k) for a list of service names, or 0.0 if absent."""
    short = true_root.replace("-service", "")
    for idx, svc in enumerate(ranking, 1):
        if svc == true_root or svc == short:
            return 1.0 / idx
    return 0.0


def _run_engines(df, inject_step, true_root):
    """Run BARO and CorrGraph on *df* and return {'baro': rr, 'corrgraph': rr}."""
    out = {}
    for name, fn in (("baro", run_baro), ("corrgraph", run_corrgraph)):
        try:
            out[name] = _mrr_for_ranking(fn(df.copy(), inject_step), true_root)
        except Exception:
            out[name] = 0.0
    return out


def measure_cell_dv(parquet_path, target_service, inject_step, groups=None):
    """Measure DV(service, group) = MRR_full - MRR_masked across all services and groups."""
    groups = groups or METRIC_GROUPS
    t_wall, t_cpu = time.perf_counter(), time.process_time()
    df = pd.read_parquet(parquet_path)
    full_mrr = _run_engines(df, inject_step, target_service)

    services = sorted({c.rsplit("_", 1)[0] for c in df.columns if c != "time"})
    cells = {}
    for svc in services:
        for grp in groups:
            m_mrr = _run_engines(_apply_mask(df, svc, [grp], inject_step), inject_step, target_service)
            cells[f"{svc}/{grp}"] = {
                "dv_baro": round(full_mrr["baro"] - m_mrr["baro"], 6),
                "dv_corrgraph": round(full_mrr["corrgraph"] - m_mrr["corrgraph"], 6),
            }
    return {
        "wall_s": round(time.perf_counter() - t_wall, 4),
        "cpu_s": round(time.process_time() - t_cpu, 4),
        "full_mrr": full_mrr,
        "cells": cells,
    }


def measure_direct_tier_dv(df, target_service, inject_step, services=None):
    """V2 direct tier DV per service: RR(keep groups in tier) - RR(hide all groups)."""
    services = services or sorted({c.rsplit("_", 1)[0] for c in df.columns if c != "time"})
    out = {}
    for svc in services:
        hide_all = _run_engines(_apply_mask(df, svc, METRIC_GROUPS, inject_step), inject_step, target_service)
        svc_dvs = {}
        for tier in TIER_NAMES:
            hidden = [g for g in METRIC_GROUPS if g not in TIER_GROUPS[tier]]
            masked = _apply_mask(df, svc, hidden, inject_step) if hidden else df
            tier_mrr = _run_engines(masked, inject_step, target_service)
            svc_dvs[tier] = {
                "dv_baro": round(tier_mrr["baro"] - hide_all["baro"], 6),
                "dv_corrgraph": round(tier_mrr["corrgraph"] - hide_all["corrgraph"], 6),
            }
        out[svc] = svc_dvs
    return out


def run_placebo_mask(parquet_path, target_service, inject_step, top_services, seed=42):
    """Mask one random non-top (service, group) cell as a null control."""
    df = pd.read_parquet(parquet_path)
    all_svcs = sorted({c.rsplit("_", 1)[0] for c in df.columns if c != "time"})
    pool = [s for s in all_svcs if s not in top_services] or all_svcs

    rng = random.Random(seed)
    svc = rng.choice(pool)
    grp = rng.choice(METRIC_GROUPS)

    full_mrr = _run_engines(df, inject_step, target_service)
    masked_mrr = _run_engines(_apply_mask(df, svc, [grp], inject_step), inject_step, target_service)
    dv_baro = full_mrr["baro"] - masked_mrr["baro"]
    dv_cg = full_mrr["corrgraph"] - masked_mrr["corrgraph"]
    suspect = abs(dv_baro) > 0.05
    if suspect:
        warnings.warn(f"Placebo mask ({svc}/{grp}) had unexpected DV={dv_baro:.4f}", stacklevel=2)
    return {
        "service": svc,
        "group": grp,
        "dv_baro": round(dv_baro, 6),
        "dv_corrgraph": round(dv_cg, 6),
        "suspect": suspect,
    }
