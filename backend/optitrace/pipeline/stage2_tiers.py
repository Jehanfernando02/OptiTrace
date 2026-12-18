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
