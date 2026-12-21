"""Stage 6: simple baseline allocators and decision-gate validation."""
import json
from pathlib import Path
import random

from optitrace.allocation.knapsack import total_cost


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


def min_budget_for_retention(mrr_by_budget, full_mrr, fraction=0.90):
    """Return smallest budget achieving >= *fraction* of *full_mrr*, or None if unreached."""
    target = fraction * full_mrr
    for budget in sorted(mrr_by_budget):
        if mrr_by_budget[budget] >= target:
            return {
                "min_budget": budget,
                "target_mrr": round(target, 4),
                "achieved_mrr": round(mrr_by_budget[budget], 4),
                "note": "Report alongside structure_only and fixed_latency_cpu, which often match it.",
            }
    return {"min_budget": None, "target_mrr": round(target, 4), "achieved_mrr": None, "note": "Target not reached."}


def evaluate_decision_gate(delta_auc, ci_95, p_holm, required_margin=0.05):
    """Evaluate pre-registered +0.05 MRR gate honestly without post-hoc adjustments."""
    lo, hi = ci_95
    excludes_zero = lo > 0 or hi < 0
    if delta_auc >= required_margin and excludes_zero and p_holm < 0.05:
        verdict = "win"
    elif delta_auc <= -required_margin and excludes_zero and p_holm < 0.05:
        verdict = "loss"
    else:
        verdict = "tie"
    return {
        "required_margin": required_margin,
        "delta_auc": round(delta_auc, 4),
        "ci_95": [round(lo, 4), round(hi, 4)],
        "p_holm": round(p_holm, 4),
        "verdict": verdict,
        "gate_met": verdict == "win",
    }


def run_stage6(services, floors, budget, results_path=None, topo_order=None, crit_order=None):
    """Generate baseline plans at *budget* and attach frozen evaluation summary if present."""
    baselines = baseline_plans(services, floors, budget, topo_order=topo_order, crit_order=crit_order)
    frozen = None
    if results_path is not None and Path(results_path).exists():
        frozen = json.loads(Path(results_path).read_text())
    return {
        "budget": budget,
        "baseline_plans": baselines,
        "baseline_costs": {k: total_cost(p) for k, p in baselines.items()},
        "frozen_summary": frozen,
    }
