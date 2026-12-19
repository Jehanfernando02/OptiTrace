"""RCA engine wrappers (BARO primary, CorrGraph cross-check)."""
from pathlib import Path
import sys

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
