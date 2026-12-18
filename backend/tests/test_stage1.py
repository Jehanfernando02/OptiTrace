"""Tests for Stage 1 floors."""
import pytest

from optitrace.pipeline.stage1_floors import assign_floors, floor_for


def test_floor_for_known_and_unknown_labels():
    assert floor_for("critical") == "deep"
    assert floor_for("high") == "medium"
    assert floor_for("low") == "basic"
    assert floor_for("unknown") == "basic"
    assert floor_for(None) == "basic"


def test_assign_floors_with_override():
    services = [
        {"service_id": "payment-service", "criticality": "critical"},
        {"service_id": "menu-service", "criticality": "low"},
    ]
    assert assign_floors(services) == {"payment-service": "deep", "menu-service": "basic"}
    # engineer raises menu-service to medium
    floors = assign_floors(services, overrides={"menu-service": "medium"})
    assert floors["menu-service"] == "medium"
    with pytest.raises(ValueError):
        assign_floors(services, overrides={"menu-service": "ultra"})
