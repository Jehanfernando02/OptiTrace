"""Stage 2: metric groups and tier costs."""

# Seven non-overlapping metric groups per service (see config.yaml)
METRIC_GROUPS = ["latency", "latency_p50", "latency_p90", "cpu", "memory", "load", "error"]

# Cost of each monitoring tier, in budget units
TIER_COSTS = {
    "basic": 1,
    "medium": 2,
    "deep": 7,
}
TIER_NAMES = ["basic", "medium", "deep"]

# Metric groups visible at each tier
TIER_GROUPS = {
    "basic": {"latency"},
    "medium": {"latency", "cpu"},
    "deep": set(METRIC_GROUPS),
}

# Recorded deviation from the original scope: deep was first costed at 3u.
DEVIATION_NOTE = (
    "Deep changed from 3u (scope v0) to 7u after the tier-freeze review, "
    "to reflect full distributed-tracing overhead."
)


def build_cell_table(services):
    """One row per (service, metric group) cell, with the tiers that include it."""
    rows = []
    for svc in services:
        for grp in METRIC_GROUPS:
            rows.append({
                "service": svc,
                "group": grp,
                "tier_basic": int(grp in TIER_GROUPS["basic"]),
                "tier_medium": int(grp in TIER_GROUPS["medium"]),
                "tier_deep": int(grp in TIER_GROUPS["deep"]),
            })
    return rows


def max_budget(services):
    """Cost of giving every service the deep tier."""
    return len(services) * TIER_COSTS["deep"]


def run_stage2(services):
    """Return the metric taxonomy, cost model and cell table for these services."""
    return {
        "metric_groups": METRIC_GROUPS,
        "tier_costs": TIER_COSTS,
        "deviation_note": DEVIATION_NOTE,
        "cell_table": build_cell_table(services),
        "max_budget_units": max_budget(services),
    }
