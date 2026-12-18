"""Stage 1: safety floors from engineer-confirmed criticality."""
from optitrace.pipeline.stage2_tiers import TIER_COSTS

# Criticality label -> minimum monitoring tier
CRITICALITY_TO_FLOOR = {
    "critical": "deep",
    "high": "medium",
    "medium": "basic",
    "low": "basic",
}
TIER_ORDER = {"basic": 0, "medium": 1, "deep": 2}


def floor_for(criticality):
    """Minimum tier for a criticality label. Unknown labels fall back to basic."""
    return CRITICALITY_TO_FLOOR.get(criticality, "basic")


def assign_floors(services, overrides=None):
    """
    Map each service dict (from Stage 0) to a floor tier.
    `overrides` is {service_id: tier} from the engineer and always wins.
    Every service keeps at least basic.
    """
    overrides = overrides or {}
    floors = {}
    for svc in services:
        sid = svc["service_id"]
        if sid in overrides:
            if overrides[sid] not in TIER_ORDER:
                raise ValueError(f"unknown tier '{overrides[sid]}' for {sid}")
            floors[sid] = overrides[sid]
        else:
            floors[sid] = floor_for(svc.get("criticality"))
    return floors


def floor_cost(floors):
    """Total budget units needed just to satisfy every floor."""
    return sum(TIER_COSTS[tier] for tier in floors.values())


def run_stage1(services, budget=None, overrides=None):
    """
    Return floors and their cost. If a budget is given and the floors alone
    exceed it, the plan is reported as infeasible instead of silently clipped.
    """
    floors = assign_floors(services, overrides)
    cost = floor_cost(floors)
    return {
        "floors": floors,
        "floor_cost": cost,
        "budget": budget,
        "feasible": budget is None or cost <= budget,
    }
