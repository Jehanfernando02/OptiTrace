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


def _rank_svc(item):
    """Accept either raw column names ('svc_cpu') or plain service names ('svc')."""
    return extract_svc(item) or item


def reciprocal_rank(ranks, gt_svc):
    """1 / rank of the first entry matching *gt_svc*, or 0.0 if absent."""
    for i, item in enumerate(ranks):
        if _rank_svc(item) == gt_svc:
            return 1.0 / (i + 1)
    return 0.0


def ac_at_k(ranks, gt_svc, k):
    """1 if *gt_svc* appears in top *k* ranks, else 0."""
    return int(any(_rank_svc(item) == gt_svc for item in ranks[:k]))


def avg_at_5(ranks, gt_svc):
    """Mean AC@k for k=1..5 when hit, matching BARO/RCAEval convention."""
    return sum(ac_at_k(ranks, gt_svc, k) / k for k in range(1, 6) if ac_at_k(ranks, gt_svc, k))


def compute_metrics(ranks, gt_svc):
    """Return dict with mrr, ac1, ac3 and avg5."""
    return {
        "mrr": reciprocal_rank(ranks, gt_svc),
        "ac1": ac_at_k(ranks, gt_svc, 1),
        "ac3": ac_at_k(ranks, gt_svc, 3),
        "avg5": avg_at_5(ranks, gt_svc),
    }
