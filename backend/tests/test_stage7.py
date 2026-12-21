"""Tests for Stage 7 flags, evidence report, reproducibility manifest and plan."""
from optitrace.pipeline.stage7_plan import (
    build_evidence_report,
    build_plan,
    build_reproducibility_manifest,
    detect_telemetry_flags,
    run_stage7,
)


def test_detect_telemetry_flags():
    dvs = {
        "api-gateway": {"basic": 0.01, "medium": 0.04, "deep": 0.02, "source": "measured"},
        "payment-service": {"basic": 0.01, "medium": 0.03, "deep": 0.07, "source": "measured"},
    }
    flags = detect_telemetry_flags(
        dvs,
        redundant_pairs=[("api-gateway", "payment-service")],
        tool_disagreements=["payment-service"],
    )
    assert any(f["type"] == "non_monotone_dilution" for f in flags["api-gateway"])
    assert any(f["type"] == "pairwise_redundancy" for f in flags["api-gateway"])
    assert any(f["type"] == "tool_disagreement" for f in flags["payment-service"])


def test_evidence_report_never_invents_confidence():
    rep = build_evidence_report(
        ["api-gateway", "menu-service"],
        {"api-gateway": "deep", "menu-service": "basic"},
        {
            "api-gateway": {"deep": 0.05, "source": "measured"},
            "menu-service": {"basic": 0.0, "source": "predicted-structure"},
        },
        confidence_by_svc={"api-gateway": [0.01, 0.09]},
    )
    assert rep["api-gateway"]["confidence"] == [0.01, 0.09]
    assert rep["menu-service"]["confidence"] == "Insufficient evidence"
    assert rep["menu-service"]["rca_method"] == "None (predicted)"


def test_manifest_and_run_stage7(tmp_path):
    floors = {"api-gateway": "deep", "menu-service": "basic"}
    man = build_reproducibility_manifest(budget=10, floors=floors)
    assert man["floor_cost"] == 7 + 1
    assert man["tier_costs"] == {"basic": 1, "medium": 2, "deep": 7}

    out_file = tmp_path / "plan.json"
    plan = run_stage7(
        ["api-gateway", "menu-service"],
        {"api-gateway": "deep", "menu-service": "medium"},
        floors,
        {
            "api-gateway": {"basic": 0.0, "medium": 0.03, "deep": 0.02, "source": "measured"},
            "menu-service": {"basic": 0.0, "medium": 0.02, "deep": 0.02, "source": "measured"},
        },
        {"api-gateway": "critical", "menu-service": "low"},
        budget=10,
        output_path=out_file,
    )
    assert out_file.exists()
    assert plan["budget_adherence_verified"] is True
    assert plan["floor_adherence_verified"] is True
    assert "Mandatory Stage 1 floor" in plan["monitoring_plan"]["api-gateway"]["reason"]
