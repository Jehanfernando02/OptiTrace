"""Tests for Stage 3 masked replay, placebo control, pairwise masking and leakage checks."""
import numpy as np
import pandas as pd
import pytest

from optitrace.pipeline.stage3_replay import (
    _apply_mask,
    _cell_columns,
    aggregate_service_dvs,
    measure_cell_dv,
    measure_direct_tier_dv,
    run_pairwise_masking,
    run_placebo_mask,
    run_stage3,
    split_train_test_cases,
    top_services_by_dv,
)


def _write_trace(tmp_path, name="case.parquet"):
    rng = np.random.default_rng(7)
    n = 30
    inj = 15
    df = pd.DataFrame({
        "time": np.arange(n),
        "api-gateway_latency": rng.normal(10.0, 0.5, n),
        "api-gateway_cpu": rng.normal(10.0, 0.5, n),
        "payment-service_latency": rng.normal(10.0, 0.5, n),
        "payment-service_cpu": rng.normal(10.0, 0.5, n),
        "payment-service_mem": rng.normal(100.0, 1.0, n),
        "menu-service_latency": rng.normal(8.0, 0.5, n),
        "menu-service_cpu": rng.normal(5.0, 0.5, n),
    })
    df.loc[df["time"] >= inj, "payment-service_cpu"] += 80.0
    df.loc[df["time"] >= inj, "payment-service_mem"] += 150.0
    pq = tmp_path / name
    df.to_parquet(pq)
    return pq, df, inj


def test_apply_mask_and_cell_columns(tmp_path):
    _, df, inj = _write_trace(tmp_path)
    assert _cell_columns(df, "payment-service", "memory") == ["payment-service_mem"]
    masked = _apply_mask(df, "payment-service", ["memory"], inj)
    assert np.allclose(masked["payment-service_mem"], df.loc[df["time"] < inj, "payment-service_mem"].mean())


def test_measure_cell_and_direct_tier_dv(tmp_path):
    pq, df, inj = _write_trace(tmp_path)
    res = measure_cell_dv(pq, "payment-service", inj, groups=["cpu", "memory", "latency"])
    assert res["full_mrr"]["baro"] == 1.0
    assert res["cells"]["payment-service/cpu"]["dv_baro"] >= 0.0

    direct = measure_direct_tier_dv(df, "payment-service", inj)
    assert set(direct["payment-service"]) == {"basic", "medium", "deep"}


def test_placebo_and_pairwise_masking(tmp_path):
    pq, _, inj = _write_trace(tmp_path)
    placebo = run_placebo_mask(pq, "payment-service", inj, top_services=["payment-service"], seed=42)
    assert placebo["service"] != "payment-service"
    assert abs(placebo["dv_baro"]) <= 0.05
    assert placebo["suspect"] is False

    pw = run_pairwise_masking(
        tmp_path,
        [{"case": "c1", "target_service": "payment-service", "inject_step": inj, "file": pq.name}],
        top_services=["payment-service", "api-gateway", "menu-service"],
        k=2,
    )
    assert pw["pairs_tested"] == [("payment-service", "api-gateway")]
    assert "payment-service|api-gateway" in pw["results"]


def test_csv_aggregation_and_train_test_leakage_guard(tmp_path):
    csv = tmp_path / "cell_dvs.csv"
    pd.DataFrame([
        {"cell_service": "payment-service", "cell_group": "latency", "dv_baro": 0.02},
        {"cell_service": "payment-service", "cell_group": "cpu", "dv_baro": 0.03},
        {"cell_service": "payment-service", "cell_group": "mem", "dv_baro": 0.04},
        {"cell_service": "menu-service", "cell_group": "latency-90", "dv_baro": 0.01},
    ]).to_csv(csv, index=False)

    agg = run_stage3(csv)
    assert agg["payment-service"] == {"basic": 0.02, "medium": 0.05, "deep": 0.09}
    assert agg["menu-service"] == {"basic": 0.0, "medium": 0.0, "deep": 0.01}
    assert top_services_by_dv(csv, k=1) == ["payment-service"]

    with pytest.raises(FileNotFoundError):
        run_stage3(tmp_path / "missing.csv")

    cases = [
        {"target_service": "payment-service", "fault_type": "cpu", "repeat": r}
        for r in range(1, 7)
    ]
    tr, te = split_train_test_cases(cases, train_repeats=(1, 2, 3))
    assert {c["repeat"] for c in tr} == {1, 2, 3}
    assert {c["repeat"] for c in te} == {4, 5, 6}
