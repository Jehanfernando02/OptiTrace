"""Stage 5: run the exact DP knapsack with engineer safety floors."""
from optitrace.allocation.knapsack import solve_exact_dp, total_cost, verify_floors


def run_stage5(services, service_dvs, budget, floors):
    """Allocate one tier per service within *budget* while holding *floors*."""
    clean = {svc: {k: v for k, v in dvs.items() if k != "source"} for svc, dvs in service_dvs.items()}
    plan, best_val = solve_exact_dp(services, clean, budget, floors=floors)
    cost = total_cost(plan)
    feasible = best_val != float("-inf") and cost <= budget and verify_floors(plan, floors)
    return {
        "plan": plan,
        "total_value": round(best_val, 4) if feasible else None,
        "total_cost": cost,
        "budget": budget,
        "feasible": feasible,
        "floors_ok": verify_floors(plan, floors),
        "budget_ok": cost <= budget,
    }
