"""RCA evaluation metrics and column helpers."""

SEED = 42

_GROUP_ALIASES = {
    "mem": "memory",
    "latency-50": "latency_p50",
    "latency-90": "latency_p90",
    "workload": "load",
}


def extract_svc(col):
    """Return service name from a '<service>_<group>' column, or None for 'time'."""
    if col == "time" or "_" not in col:
        return None
    return col.rsplit("_", 1)[0]


def norm_group(raw):
    """Map raw column suffix names (e.g. 'mem', 'latency-50') to canonical groups."""
    return _GROUP_ALIASES.get(raw, raw)
