"""Verification checks on frozen V1 and V2 (original + corrected) results."""
import json
from pathlib import Path

RESULTS_DIR = Path(__file__).resolve().parents[1] / "results"


def test_e20_manifest_and_v2_correction():
    manifest = json.loads((RESULTS_DIR / "E20_collection_manifest.json").read_text())
    assert manifest["total_runs"] == 600
    assert manifest["seed"] == 2026
    assert len(manifest["case_log"]) == 600

    orig = json.loads((RESULTS_DIR / "E20_protocol_v2_eval_v2_original_buggy_baseline.json").read_text())
    corr = json.loads((RESULTS_DIR / "E20_protocol_v2_eval.json").read_text())
    assert orig["auc_budget"]["fixed_latency_cpu"] == 0.4421
    assert corr["auc_budget"]["fixed_latency_cpu"] == 0.5115
    assert corr["H3_allocation_vs_baselines"]["gate_plus_0.05_met"] is False
