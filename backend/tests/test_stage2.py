"""Tests for Stage 2 tier definitions."""
import yaml
from pathlib import Path

from optitrace.pipeline.stage2_tiers import METRIC_GROUPS, TIER_COSTS, TIER_GROUPS

CONFIG = Path(__file__).resolve().parents[1] / "config.yaml"


def test_costs_match_config():
    cfg = yaml.safe_load(CONFIG.read_text())
    assert TIER_COSTS == cfg["tier_costs"]
    assert METRIC_GROUPS == cfg["metric_groups"]


def test_tiers_are_nested():
    assert TIER_GROUPS["basic"] <= TIER_GROUPS["medium"] <= TIER_GROUPS["deep"]
    assert TIER_GROUPS["deep"] == set(METRIC_GROUPS)
