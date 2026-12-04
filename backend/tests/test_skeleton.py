"""Commit 1 tests: backend package skeleton, config.yaml, licence, and .gitignore."""
from pathlib import Path
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]


def test_package_imports():
    import optitrace
    import optitrace.pipeline
    import optitrace.rca
    import optitrace.allocation
    import testbed

    assert optitrace.__version__ == "2.0.0"


def test_config_loads():
    cfg = yaml.safe_load((BACKEND_ROOT / "config.yaml").read_text())
    assert cfg["tier_costs"] == {"basic": 1, "medium": 2, "deep": 7}
    assert len(cfg["metric_groups"]) == 7
    assert cfg["decision_gate"]["required_margin_mrr"] == 0.05


def test_licence_and_gitignore():
    assert "MIT License" in (REPO_ROOT / "LICENSE").read_text()
    gi = (REPO_ROOT / ".gitignore").read_text().splitlines()
    assert "backend/data/" in gi
    assert "data/" in gi
