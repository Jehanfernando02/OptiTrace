"""Commit 2 tests: 20-service topology, fault definitions, and per-process OS isolation."""
import time
import numpy as np

from testbed.collector import CALL_EDGES_20, FAULT_TYPES, SEED, SERVICES_20, SERVICE_NAMES_20
from testbed.harness import TestbedManager


def test_20_service_spec_and_faults():
    assert len(SERVICES_20) == 20
    assert len(set(SERVICE_NAMES_20)) == 20
    assert len(CALL_EDGES_20) == 20
    assert FAULT_TYPES == ["cpu", "delay", "loss", "mem", "error"]
    assert SEED == 2026


def test_per_process_cpu_mem_isolation():
    """Spawn 3 services as separate OS processes; verify distinct PIDs/mem and zero CPU bleed."""
    subset = [
        {"name": "payment-service", "port": 18005, "handler": "PaymentHandler"},
        {"name": "menu-service", "port": 18003, "handler": "MenuHandler"},
        {"name": "cart-service", "port": 18012},
    ]
    tb = TestbedManager(subset, [])
    tb.start()
    try:
        pids = {svc: p.pid for svc, p in tb.procs.items()}
        assert len(set(pids.values())) == 3

        tb.reset_all()
        time.sleep(0.2)
        pre_df = tb.export_telemetry_table(duration_steps=5, step_interval=0.1)
        mems = [float(np.median(pre_df[f"{s}_mem"].values)) for s in tb.services]
        assert np.std(mems) > 0.0

        tb.inject_fault("payment-service", "cpu", 1.0)
        fault_df = tb.export_telemetry_table(duration_steps=6, step_interval=0.1)
        tb.reset_fault("payment-service")

        assert float(np.max(fault_df["payment-service_cpu"].values)) >= 75.0
        assert float(np.max(fault_df["menu-service_cpu"].values)) < 75.0
        assert float(np.max(fault_df["cart-service_cpu"].values)) < 75.0
    finally:
        tb.stop()
