"""Tests for common metrics, parquet loading, masking, and JSON I/O."""
import pandas as pd
import pytest

from optitrace.common.data_io import cell_of, load_case_df, load_json, mask_cell, mask_to_tier, save_json
from optitrace.common.metrics import (
    ac_at_k,
    avg_at_5,
    clustered_bootstrap_ci,
    compute_metrics,
    extract_svc,
    loo_service_splits,
    norm_group,
    reciprocal_rank,
)


def test_extract_svc_and_norm_group():
    assert extract_svc("payment-service_cpu") == "payment-service"
    assert extract_svc("time") is None
    assert norm_group("mem") == "memory"
    assert norm_group("latency-50") == "latency_p50"
    assert norm_group("latency-90") == "latency_p90"
    assert norm_group("workload") == "load"


def test_ranking_metrics():
    ranks = ["api-gateway_latency", "payment-service_cpu", "order-service_error"]
    assert reciprocal_rank(ranks, "payment-service") == pytest.approx(0.5)
    assert ac_at_k(ranks, "payment-service", 1) == 0
    assert ac_at_k(ranks, "payment-service", 2) == 1
    assert avg_at_5(ranks, "api-gateway") == pytest.approx(sum(1 / k for k in range(1, 6)))
    assert compute_metrics(ranks, "missing-svc")["mrr"] == 0.0


def test_clustered_bootstrap_ci_and_loo():
    vals = [0.1, 0.1, 0.9, 0.9, 0.5, 0.5]
    clusters = ["a_cpu", "a_cpu", "b_cpu", "b_cpu", "c_delay", "c_delay"]
    lo, hi = clustered_bootstrap_ci(vals, clusters, n=500, seed=42)
    assert 0.1 <= lo <= hi <= 0.9

    cases = [{"gt": "a", "rep": 1}, {"gt": "a", "rep": 2}, {"gt": "b", "rep": 1}]
    splits = list(loo_service_splits(cases))
    assert len(splits) == 2
    assert all(len(tr) + len(te) == 3 for _, tr, te in splits)


def test_load_and_mask_cell_and_tier(tmp_path):
    df = pd.DataFrame({
        "timestamp": [0, 1, 2, 3],
        "payment-service_latency": [10.0, 10.0, 50.0, 50.0],
        "payment-service_cpu": [5.0, 5.0, 90.0, 90.0],
        "payment-service_mem": [100.0, 100.0, 220.0, 220.0],
        "payment-service_label": ["ok", "ok", "bad", "bad"],
    })
    pq = tmp_path / "case.parquet"
    df.to_parquet(pq)
    loaded = load_case_df(tmp_path)
    assert "time" in loaded.columns
    assert "payment-service_label" not in loaded.columns
    assert cell_of("payment-service_mem") == ("payment-service", "memory")

    masked_mem = mask_cell(loaded, "payment-service", "memory", inject_time=2)
    assert list(masked_mem["payment-service_mem"]) == [100.0, 100.0, 100.0, 100.0]

    tiered = mask_to_tier(loaded, {"payment-service": "medium"}, inject_step=2)
    assert list(tiered["payment-service_cpu"]) == [5.0, 5.0, 90.0, 90.0]
    assert list(tiered["payment-service_mem"]) == [100.0, 100.0, 100.0, 100.0]


def test_json_io_and_empty_prefault_fallback(tmp_path):
    out = save_json(tmp_path / "nested" / "res.json", {"mrr": 0.5})
    assert load_json(out) == {"mrr": 0.5}

    df = pd.DataFrame({"time": [5, 6], "svc_cpu": [10.0, 30.0]})
    masked = mask_cell(df, "svc", "cpu", inject_time=0)
    assert list(masked["svc_cpu"]) == [20.0, 20.0]
