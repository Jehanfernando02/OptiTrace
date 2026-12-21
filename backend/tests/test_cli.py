"""End-to-end CLI tests (cold-start run and eval)."""
import json
from pathlib import Path

from optitrace.cli import main

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def test_cli_cold_start_run(tmp_path):
    out_file = tmp_path / "plan.json"
    rc = main([
        "run",
        "--config", str(BACKEND_ROOT / "config.yaml"),
        "--repo", str(BACKEND_ROOT),
        "--budget", "35",
        "--cold-start",
        "--out", str(out_file),
    ])
    assert rc == 0
    assert out_file.exists()
    plan = json.loads(out_file.read_text())
    assert plan["budget_adherence_verified"] is True
    assert plan["floor_adherence_verified"] is True
    assert all(v["provenance"] == "predicted-structure" for v in plan["monitoring_plan"].values())


def test_cli_eval_command():
    rc = main(["eval", "--config", str(BACKEND_ROOT / "config.yaml"), "--budget", "35"])
    assert rc == 0
