"""Stage 6: simple baseline allocators and decision-gate validation."""
import random

from optitrace.allocation.knapsack import total_cost
from optitrace.pipeline.stage2_tiers import TIER_COSTS


def upgrade_by_order(order, floors, budget, prefer_medium_first=True):
    """
    Upgrade services above *floors* within *budget* following *order*.
    - prefer_medium_first=True  -> give every service Medium (latency+cpu) before any Deep (fixed_latency_cpu).
    - prefer_medium_first=False -> upgrade highest-priority services all the way to Deep first (criticality_only).
    """
    plan = dict(floors)
    spent = total_cost(plan)
    if prefer_medium_first:
        for svc in order:
            if plan[svc] == "basic" and spent + 1 <= budget:
                plan[svc] = "medium"
                spent += 1
        for svc in order:
            if plan[svc] == "medium" and spent + 5 <= budget:
                plan[svc] = "deep"
                spent += 5
    else:
        for svc in order:
            if plan[svc] == "basic" and spent + 1 <= budget:
                plan[svc] = "medium"
                spent += 1
            if plan[svc] == "medium" and spent + 5 <= budget:
                plan[svc] = "deep"
                spent += 5
    return plan


def uniform_plan(services, floors, budget):
    """Round-robin upgrades across *services* while respecting *floors* and *budget*."""
    plan = dict(floors)
    spent = total_cost(plan)
    changed = True
    while changed:
        changed = False
        for svc in services:
            if plan[svc] == "basic" and spent + 1 <= budget:
                plan[svc] = "medium"
                spent += 1
                changed = True
            elif plan[svc] == "medium" and spent + 5 <= budget:
                plan[svc] = "deep"
                spent += 5
                changed = True
    return plan


def baseline_plans(services, floors, budget, topo_order=None, crit_order=None, seed=42):
    """Return comparison baseline plans at *budget* (using corrected fixed_latency_cpu)."""
    topo = topo_order or list(services)
    crit = crit_order or list(services)
    rng = random.Random(seed)
    rand_order = list(services)
    rng.shuffle(rand_order)
    return {
        "fixed_latency_cpu": upgrade_by_order(crit, floors, budget, prefer_medium_first=True),
        "criticality_only": upgrade_by_order(crit, floors, budget, prefer_medium_first=False),
        "structure_only": upgrade_by_order(topo, floors, budget, prefer_medium_first=True),
        "uniform": uniform_plan(services, floors, budget),
        "random": upgrade_by_order(rand_order, floors, budget, prefer_medium_first=True),
    }
