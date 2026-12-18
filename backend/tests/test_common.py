"""Tests for column helpers and RCA ranking metrics."""
import pytest

from optitrace.common.metrics import (
    ac_at_k,
    avg_at_5,
    compute_metrics,
    extract_svc,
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
