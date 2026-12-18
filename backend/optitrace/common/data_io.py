"""Shared telemetry parquet loading, masking, and JSON I/O."""
import json
from pathlib import Path
import pandas as pd

from optitrace.common.metrics import extract_svc, norm_group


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
