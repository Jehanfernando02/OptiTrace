"""Tests for column helpers, RCA ranking metrics, bootstrap CI and splits."""
import pytest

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
