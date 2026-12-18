"""Tests for Stage 2 tier definitions."""
import yaml
from pathlib import Path

from optitrace.pipeline.stage2_tiers import (
    METRIC_GROUPS,
    TIER_COSTS,
    TIER_GROUPS,
    build_cell_table,
    max_budget,
    run_stage2,
)

CONFIG = Path(__file__).resolve().parents[1] / "config.yaml"
SERVICES = ["api-gateway", "payment-service", "menu-service"]


def test_costs_match_config():
    cfg = yaml.safe_load(CONFIG.read_text())
    assert TIER_COSTS == cfg["tier_costs"]
    assert METRIC_GROUPS == cfg["metric_groups"]


def test_tiers_are_nested():
    assert TIER_GROUPS["basic"] <= TIER_GROUPS["medium"] <= TIER_GROUPS["deep"]
    assert TIER_GROUPS["deep"] == set(METRIC_GROUPS)


def test_cell_table_has_one_row_per_service_group():
    rows = build_cell_table(SERVICES)
    assert len(rows) == len(SERVICES) * len(METRIC_GROUPS)
    latency = next(r for r in rows if r["group"] == "latency")
    assert (latency["tier_basic"], latency["tier_medium"], latency["tier_deep"]) == (1, 1, 1)
    memory = next(r for r in rows if r["group"] == "memory")
    assert (memory["tier_basic"], memory["tier_medium"], memory["tier_deep"]) == (0, 0, 1)


def test_max_budget_and_run_stage2():
    assert max_budget(SERVICES) == 21
    out = run_stage2(SERVICES)
    assert out["max_budget_units"] == 21
    assert "3u" in out["deviation_note"]
