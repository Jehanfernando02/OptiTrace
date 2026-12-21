"""Tests for Stage 6 baselines, 90% retention budget and decision gate."""
from optitrace.pipeline.stage6_validate import (
    baseline_plans,
    evaluate_decision_gate,
    min_budget_for_retention,
    run_stage6,
)

SERVICES = ["api-gateway", "payment-service", "menu-service"]
FLOORS = {"api-gateway": "basic", "payment-service": "basic", "menu-service": "basic"}


def test_fixed_latency_cpu_prefers_medium_before_deep():
    plans = baseline_plans(SERVICES, FLOORS, budget=6)
    # 6u across 3 basic services -> all 3 upgraded to medium (3 * 2u = 6u)
    assert plans["fixed_latency_cpu"] == {s: "medium" for s in SERVICES}
    # criticality_only upgrades highest-priority service all the way to deep first (7u too big -> medium, medium, basic)
    assert plans["criticality_only"]["api-gateway"] == "medium"


def test_min_budget_retention_and_decision_gate():
    ret = min_budget_for_retention({26: 0.35, 36: 0.50, 49: 0.55}, full_mrr=0.54, fraction=0.90)
    assert ret["min_budget"] == 36

    tie = evaluate_decision_gate(-0.001, (-0.0165, 0.0126), p_holm=1.0)
    assert tie["verdict"] == "tie" and tie["gate_met"] is False

    win = evaluate_decision_gate(0.06, (0.01, 0.11), p_holm=0.01)
    assert win["verdict"] == "win" and win["gate_met"] is True


def test_run_stage6_returns_baseline_costs():
    out = run_stage6(SERVICES, FLOORS, budget=6)
    assert all(cost <= 6 for cost in out["baseline_costs"].values())
