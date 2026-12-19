"""RCA engine wrappers (BARO primary, CorrGraph cross-check)."""
from pathlib import Path
import sys
import numpy as np

from optitrace.common.metrics import extract_svc

# Support an optional sibling baro/ checkout if baro isn't installed in site-packages.
_SIBLING_BARO = Path(__file__).resolve().parents[3] / "baro"
if _SIBLING_BARO.exists() and str(_SIBLING_BARO) not in sys.path:
    sys.path.insert(0, str(_SIBLING_BARO))

from baro.root_cause_analysis import robust_scorer


def run_baro(df, inject_step):
    """Run BARO robust_scorer and return deduplicated service ranking (highest suspicion first)."""
    try:
        out = robust_scorer(df, inject_time=inject_step)
    except Exception:
        return []
    ranked, seen = [], set()
    for col in out.get("ranks", []):
        svc = extract_svc(col)
        if svc and svc not in seen:
            seen.add(svc)
            ranked.append(svc)
    return ranked


def run_corrgraph(df, inject_step, threshold=0.7, normalize_degree=True):
    """Vectorized correlation-graph scorer used strictly as a cross-check on BARO."""
    normal = df[df["time"] < inject_step].drop(columns="time")
    anomal = df[df["time"] >= inject_step].drop(columns="time")
    if len(normal) < 3 or anomal.empty:
        return []

    stds = normal.std().replace(0, 1)
    z_vals = ((anomal - normal.mean()) / stds).abs().max().fillna(0.0).values
    cols = anomal.columns.tolist()

    corr = anomal.corr().fillna(0.0).values.copy()
    np.fill_diagonal(corr, 0.0)
    adj = (np.abs(corr) >= threshold).astype(float)
    degrees = adj.sum(axis=1)

    if normalize_degree:
        with np.errstate(divide="ignore", invalid="ignore"):
            nb = np.where(degrees > 0, (adj @ z_vals) / degrees, 0.0)
    else:
        nb = adj @ z_vals

    svc_scores = {}
    for col, score in zip(cols, z_vals + 0.5 * nb):
        svc = extract_svc(col)
        if svc:
            svc_scores[svc] = svc_scores.get(svc, 0.0) + float(score)
    return [svc for svc, _ in sorted(svc_scores.items(), key=lambda kv: -kv[1])]
