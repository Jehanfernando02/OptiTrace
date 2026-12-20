"""Tests for Stage 4 value estimation, redundancy discounts and cold-start."""
import json

from optitrace.pipeline.stage4_estimation import (
    apply_interaction_discounts,
    compute_topology_features,
    fill_missing_with_lookup,
    load_topology_from_stage0,
    run_stage4,
    structure_prior_dv,
)


def test_topology_features_and_structure_prior(tmp_path):
    edges = [{"from": "api-gateway", "to": "order-service"}, {"from": "order-service", "to": "payment-service"}]
    s0_file = tmp_path / "stage0.json"
    s0_file.write_text(json.dumps({"topology": edges}))

    loaded = load_topology_from_stage0(s0_file)
    assert loaded == edges

    feats = compute_topology_features(["api-gateway", "order-service", "payment-service"], loaded)
    assert feats["api-gateway"]["depth"] == 0
    assert feats["order-service"]["dependants"] == 1
    assert feats["payment-service"]["depth"] == 2

    prior = structure_prior_dv("order-service", feats)
    assert prior["basic"] == 0.0
    assert prior["deep"] > prior["medium"] > 0.0


def test_lookup_fills_unmeasured_services():
    measured = {
        "payment-service": {"basic": 0.01, "medium": 0.03, "deep": 0.05},
        "order-service": {"basic": 0.01, "medium": 0.05, "deep": 0.07},
    }
    filled = fill_missing_with_lookup(measured, ["payment-service", "order-service", "menu-service"])
    assert filled["menu-service"] == {"basic": 0.01, "medium": 0.04, "deep": 0.06}


def test_interaction_discounts_and_run_stage4_provenance():
    dvs = {
        "payment-service": {"basic": 0.0, "medium": 0.03, "deep": 0.06},
        "currency-service": {"basic": 0.0, "medium": 0.02, "deep": 0.04},
    }
    adj, log = apply_interaction_discounts(dvs, {"payment-service|currency-service": {"excess_baro": -0.02}})
    assert len(log) == 1 and log[0]["discounted_service"] == "currency-service"
    assert adj["currency-service"]["deep"] == 0.03

    # Measured zero/negative DV must retain 'measured' provenance
    merged = run_stage4(
        {"menu-service": {"basic": 0.0, "medium": -0.01, "deep": 0.0}},
        ["menu-service", "cart-service"],
    )
    assert merged["menu-service"]["source"] == "measured"
    assert merged["cart-service"]["source"] == "predicted-lookup"

    # Pure cold start falls back to structure prior
    cold = run_stage4({}, ["api-gateway", "order-service"], topology_edges=[{"from": "api-gateway", "to": "order-service"}])
    assert all(cold[s]["source"] == "predicted-structure" for s in cold)
