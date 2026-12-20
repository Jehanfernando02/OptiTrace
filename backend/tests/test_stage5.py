"""Tests verifying Stage 5 exact DP against brute-force search."""
from optitrace.allocation.knapsack import (
    solve_exact_dp,
    solve_exhaustive,
    total_cost,
    verify_floors,
)

SERVICES = ["api-gateway", "payment-service", "order-service", "menu-service"]
DVS = {
    "api-gateway": {"basic": 0.01, "medium": 0.04, "deep": 0.02},
    "payment-service": {"basic": 0.01, "medium": 0.05, "deep": 0.09},
    "order-service": {"basic": 0.01, "medium": 0.03, "deep": 0.04},
    "menu-service": {"basic": 0.0, "medium": 0.02, "deep": 0.03},
}
FLOORS = {"api-gateway": "medium", "payment-service": "medium", "order-service": "basic", "menu-service": "basic"}


def test_dp_matches_exhaustive_search_across_budgets():
    for budget in (6, 8, 12, 16, 20):
        dp_plan, dp_val = solve_exact_dp(SERVICES, DVS, budget, floors=FLOORS)
        bf_plan, bf_val = solve_exhaustive(SERVICES, DVS, budget, floors=FLOORS)
        assert abs(dp_val - bf_val) < 1e-9
        assert verify_floors(dp_plan, FLOORS)
        assert total_cost(dp_plan) <= budget
        assert bf_plan is not None
