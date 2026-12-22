"""Verification checks on frozen V1, V2, V3, V4 results, protocols and deviations log."""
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


def test_v3_and_v4_honest_outcomes():
    audit = json.loads((RESULTS_DIR / "E20_v3_feasibility_audit.json").read_text())
    assert audit["verdict"] == "does not add information"

    v3 = json.loads((RESULTS_DIR / "E20_v3_confirmatory_eval.json").read_text())
    assert v3["h1_gate_pass_plus_005"] is False

    tight = json.loads((RESULTS_DIR / "E20_v3_tight_budget_cis.json").read_text())
    assert all(
        rec["p_holm"] >= 0.05
        for b in ("26", "36")
        for rec in tight[b]["v2_direct_dp_vs"].values()
    )

    v4 = json.loads((RESULTS_DIR / "E20_v4_tight_eval.json").read_text())
    assert v4["gate_pass_plus_005_holm"] is False

    ml = json.loads((RESULTS_DIR / "E_ml_final_eval_seed4026.json").read_text())
    assert ml["verdict"] == "EXCLUDE_ML_NEGATIVE_RESULT"


def test_protocols_and_deviations_log():
    for fname in ("PROTOCOL_V3.md", "PROTOCOL_V3_CONFIRMATORY.md", "PROTOCOL_V4_TIGHT.md", "PROTOCOL_ML.md"):
        assert (RESULTS_DIR / "protocols" / fname).exists()
    log = (RESULTS_DIR / "DEVIATIONS_LOG.md").read_text()
    assert "fixed_latency_cpu" in log
    assert "0.5115" in log
    assert "SEED=4026" in log
