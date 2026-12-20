"""Multiple-choice knapsack solved by dynamic programming (exact)."""
from itertools import product

from optitrace.pipeline.stage2_tiers import TIER_COSTS, TIER_NAMES


def solve_exact_dp(services, service_tier_values, budget, floors=None):
    """
    Pick one tier per service maximising total value within *budget*,
    never below *floors*. Returns (plan_dict, total_value).
    """
    floors = floors or {}
    n = len(services)
    NEG_INF = float("-inf")
    dp = [[NEG_INF] * (budget + 1) for _ in range(n + 1)]
    choice = [[None] * (budget + 1) for _ in range(n + 1)]
    dp[0][0] = 0.0

    for i, svc in enumerate(services, 1):
        min_cost = TIER_COSTS[floors.get(svc, "basic")]
        for b in range(budget + 1):
            if dp[i - 1][b] == NEG_INF:
                continue
            for tier in TIER_NAMES:
                cost = TIER_COSTS[tier]
                if cost < min_cost or b + cost > budget:
                    continue
                val = dp[i - 1][b] + service_tier_values[svc].get(tier, 0.0)
                if val > dp[i][b + cost]:
                    dp[i][b + cost] = val
                    choice[i][b + cost] = tier

    best_val, best_b = NEG_INF, 0
    for b in range(budget + 1):
        if dp[n][b] > best_val:
            best_val, best_b = dp[n][b], b

    if best_val == NEG_INF:
        return {svc: floors.get(svc, "basic") for svc in services}, NEG_INF

    plan = {}
    b = best_b
    for i in range(n, 0, -1):
        tier = choice[i][b]
        plan[services[i - 1]] = tier
        b -= TIER_COSTS[tier]
    return plan, best_val


def total_cost(plan):
    """Total budget units spent by *plan*."""
    return sum(TIER_COSTS[t] for t in plan.values())


def verify_floors(plan, floors):
    """True iff every service stays at or above its floor."""
    return all(TIER_COSTS[plan[s]] >= TIER_COSTS[floors.get(s, "basic")] for s in plan)


def solve_exhaustive(services, service_tier_values, budget, floors=None):
    """Brute-force oracle for small n to verify solve_exact_dp optimality."""
    floors = floors or {}
    best_plan, best_val = None, float("-inf")
    for combo in product(TIER_NAMES, repeat=len(services)):
        cand = dict(zip(services, combo))
        if not verify_floors(cand, floors) or total_cost(cand) > budget:
            continue
        val = sum(service_tier_values[s].get(t, 0.0) for s, t in cand.items())
        if val > best_val:
            best_val, best_plan = val, cand
    return best_plan, best_val
