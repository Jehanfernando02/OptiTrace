"""Tests for BARO and CorrGraph RCA wrappers."""
import numpy as np
import pandas as pd

from optitrace.rca.engines import run_baro, run_corrgraph


def _synthetic_trace():
    rng = np.random.default_rng(42)
    n = 30
    inj = 15
    df = pd.DataFrame({
        "time": np.arange(n),
        "api-gateway_cpu": rng.normal(10.0, 1.0, n),
        "api-gateway_latency": rng.normal(20.0, 2.0, n),
        "payment-service_cpu": rng.normal(12.0, 1.0, n),
        "payment-service_latency": rng.normal(15.0, 1.5, n),
        "menu-service_cpu": rng.normal(8.0, 1.0, n),
        "menu-service_latency": rng.normal(10.0, 1.0, n),
    })
    df.loc[df["time"] >= inj, "payment-service_cpu"] += 60.0
    df.loc[df["time"] >= inj, "payment-service_latency"] += 80.0
    return df, inj


def test_baro_and_corrgraph_find_faulty_service():
    df, inj = _synthetic_trace()
    baro_ranks = run_baro(df, inj)
    cg_ranks = run_corrgraph(df, inj)
    assert baro_ranks[0] == "payment-service"
    assert cg_ranks[0] == "payment-service"
    assert len(set(cg_ranks)) == 3


def test_corrgraph_handles_insufficient_prefault():
    df, _ = _synthetic_trace()
    assert run_corrgraph(df, inject_step=1) == []
