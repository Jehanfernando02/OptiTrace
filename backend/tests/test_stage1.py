"""Tests for Stage 1 floors."""
import pytest

from optitrace.pipeline.stage1_floors import assign_floors, floor_cost, floor_for, run_stage1

SERVICES = [
    {"service_id": "payment-service", "criticality": "critical"},
    {"service_id": "user-service", "criticality": "high"},
    {"service_id": "menu-service", "criticality": "low"},
]


def test_floor_for_known_and_unknown_labels():
    assert floor_for("critical") == "deep"
    assert floor_for("high") == "medium"
    assert floor_for("low") == "basic"
    assert floor_for("unknown") == "basic"
    assert floor_for(None) == "basic"


def test_assign_floors_with_override():
    floors = assign_floors(SERVICES)
    assert floors == {"payment-service": "deep", "user-service": "medium", "menu-service": "basic"}
    # engineer raises menu-service to medium
    floors = assign_floors(SERVICES, overrides={"menu-service": "medium"})
    assert floors["menu-service"] == "medium"
    with pytest.raises(ValueError):
        assign_floors(SERVICES, overrides={"menu-service": "ultra"})


def test_floor_cost_sums_tier_costs():
    assert floor_cost(assign_floors(SERVICES)) == 7 + 2 + 1


def test_run_stage1_reports_infeasible_budget():
    ok = run_stage1(SERVICES, budget=10)
    assert ok["feasible"] is True and ok["floor_cost"] == 10
    too_small = run_stage1(SERVICES, budget=9)
    assert too_small["feasible"] is False
    assert run_stage1(SERVICES)["feasible"] is True
