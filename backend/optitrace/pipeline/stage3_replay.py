"""Stage 3: counterfactual masked replay to measure telemetry diagnostic value."""
import warnings

from optitrace.common.data_io import _pre_fault_mean, cell_of
from optitrace.common.metrics import norm_group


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
