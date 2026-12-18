"""Shared telemetry parquet loading, masking, and JSON I/O."""
import json
from pathlib import Path
import pandas as pd

from optitrace.common.metrics import extract_svc, norm_group
from optitrace.pipeline.stage2_tiers import TIER_GROUPS


def cell_of(col):
    """Return (service, canonical_group) for a '<service>_<raw_group>' column."""
    svc, raw_grp = col.rsplit("_", 1)
    return svc, norm_group(raw_grp)


def load_case_df(case_path):
    """
    Load a single incident trace from a .parquet file or directory containing one.
    Keeps numeric telemetry columns and normalises 'timestamp' -> 'time'.
    """
    p = Path(case_path)
    if p.is_dir():
        parquets = sorted(p.glob("*.parquet"))
        if not parquets:
            raise FileNotFoundError(f"No parquet file in {p}")
        p = parquets[0]
    df = pd.read_parquet(p).select_dtypes(include=[float, int])
    if "timestamp" in df.columns:
        df = df.rename(columns={"timestamp": "time"})
    return df


def _pre_fault_mean(df, col, inject_time):
    pre = df.loc[df["time"] < inject_time, col]
    val = pre.mean() if not pre.empty else float("nan")
    return float(df[col].mean()) if pd.isna(val) else float(val)


def mask_cell(df, svc, grp, inject_time):
    """
    Counterfactual single-cell mask: replace (svc, canonical_grp) values with
    the pre-fault mean so the RCA engine still receives a full table.
    """
    df = df.copy()
    target_grp = norm_group(grp)
    for col in df.columns:
        if col != "time" and cell_of(col) == (svc, target_grp):
            df[col] = _pre_fault_mean(df, col, inject_time)
    return df


def mask_to_tier(df, service_tiers, inject_step):
    """
    Mask post-fault values outside each service's allocated tier using TIER_GROUPS:
      basic (latency), medium (latency + cpu), deep (all 7 groups).
    """
    df = df.copy()
    for col in df.columns:
        if col == "time":
            continue
        svc = extract_svc(col)
        tier = service_tiers.get(svc, "basic")
        allowed = TIER_GROUPS[tier]
        if norm_group(col.rsplit("_", 1)[1]) not in allowed:
            fill = _pre_fault_mean(df, col, inject_step)
            df.loc[df["time"] >= inject_step, col] = fill
    return df


def save_json(path, data):
    """Write JSON neatly, creating parent folders if needed."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=2))
    return p


def load_json(path):
    """Read and parse JSON from disk."""
    return json.loads(Path(path).read_text())
