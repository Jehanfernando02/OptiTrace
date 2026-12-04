"""
feasibility/e_v2_20svc_collect.py
==================================
20-service per-process HTTP testbed sanity check and data collection for PROTOCOL_V2.

Usage:
  --sanity-only : runs the 3-case per-service CPU/mem sanity check specified in PROTOCOL_V2.md.
                  If it fails, exits non-zero and writes E20_sanity_check.json (STOP & report).
  (default)     : runs the single 600-case collection (20 services x 5 faults x 6 repeats, SEED=2026)
                  with SHA256 manifest and machine specs -> data/results/E20_collection_manifest.json.
"""
import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from testbed.harness import SERVICES_CONFIG, TestbedManager

RESULTS = BACKEND_ROOT / "results"
OUT_DIR = BACKEND_ROOT / "data" / "testbed" / "cases"
INJECTION_LOG = RESULTS / "injection_log.jsonl"

EXTRA_SERVICES = [
    {"name": "edge-router",            "port": 8010},
    {"name": "checkout-service",       "port": 8011},
    {"name": "cart-service",           "port": 8012},
    {"name": "catalogue-service",      "port": 8013},
    {"name": "shipping-service",       "port": 8014},
    {"name": "currency-service",       "port": 8015},
    {"name": "recommendation-service", "port": 8016},
    {"name": "ad-service",             "port": 8017},
    {"name": "email-service",          "port": 8018},
    {"name": "queue-master",           "port": 8019},
]
SERVICES_20 = SERVICES_CONFIG + EXTRA_SERVICES
SERVICE_NAMES_20 = [s["name"] for s in SERVICES_20]

CALL_EDGES_20 = [
    ("edge-router", "api-gateway"),
    ("api-gateway", "checkout-service"),
    ("api-gateway", "cart-service"),
    ("api-gateway", "catalogue-service"),
    ("api-gateway", "recommendation-service"),
    ("api-gateway", "ad-service"),
    ("checkout-service", "order-service"),
    ("checkout-service", "payment-service"),
    ("checkout-service", "cart-service"),
    ("checkout-service", "currency-service"),
    ("checkout-service", "shipping-service"),
    ("order-service", "cart-service"),
    ("order-service", "shipping-service"),
    ("order-service", "queue-master"),
    ("menu-service", "catalogue-service"),
    ("recommendation-service", "catalogue-service"),
    ("payment-service", "currency-service"),
    ("shipping-service", "delivery-service"),
    ("queue-master", "shipping-service"),
    ("notification-service", "email-service"),
]

FAULT_TYPES = ["cpu", "delay", "loss", "mem", "error"]
FAULT_VALUES = {"cpu": 1.00, "delay": 0.40, "loss": 0.75, "mem": 120.0, "error": 1.00}
REPEATS = 6
SEED = 2026


def _robust_z(pre_vals, fault_vals):
    med = np.median(pre_vals)
    q75, q25 = np.percentile(pre_vals, [75, 25])
    iqr = q75 - q25
    scale = max(iqr * 0.7413 if iqr > 1e-4 else np.std(pre_vals), 1e-3)
    return float(abs(np.max(fault_vals) - med) / scale)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(65536), b""):
            h.update(ch)
    return h.hexdigest()


def _machine_specs() -> dict:
    def _cmd(args):
        try:
            return subprocess.check_output(args, text=True).strip()
        except Exception:
            return "unknown"
    return {
        "platform": platform.platform(),
        "cpu": _cmd(["sysctl", "-n", "machdep.cpu.brand_string"]),
        "ncpu": _cmd(["sysctl", "-n", "hw.ncpu"]),
        "mem_bytes": _cmd(["sysctl", "-n", "hw.memsize"]),
        "python": sys.version.split()[0],
    }


def run_sanity() -> bool:
    t0 = time.perf_counter()
    np.random.seed(SEED)
    tb = TestbedManager(SERVICES_20, CALL_EDGES_20)
    tb.start()
    tb.start_traffic(rps=10)
    time.sleep(2.0)

    targets = ["payment-service", "menu-service", "cart-service"]
    cases_out = []
    try:
        for tgt in targets:
            tb.reset_all()
            time.sleep(0.3)
            pre_df = tb.export_telemetry_table(duration_steps=12, step_interval=0.15)
            tb.inject_fault(tgt, "cpu", 1.0)
            fault_df = tb.export_telemetry_table(duration_steps=15, step_interval=0.15)
            tb.reset_fault(tgt)

            pre_mems = [float(np.median(pre_df[f"{s}_mem"].values)) for s in SERVICE_NAMES_20]
            pre_cpus = [float(np.median(pre_df[f"{s}_cpu"].values)) for s in SERVICE_NAMES_20]
            mem_std = float(np.std(pre_mems))
            mem_unique = len({round(m, 3) for m in pre_mems})
            cpu_std = float(np.std(pre_cpus))

            tgt_max_cpu = float(np.max(fault_df[f"{tgt}_cpu"].values))
            tgt_z = _robust_z(pre_df[f"{tgt}_cpu"].values, fault_df[f"{tgt}_cpu"].values)
            tgt_ok = (tgt_max_cpu >= 75.0) and (tgt_z >= 3.0)

            bleed = []
            for s in SERVICE_NAMES_20:
                if s == tgt:
                    continue
                s_max = float(np.max(fault_df[f"{s}_cpu"].values))
                s_diff = abs(float(np.mean(fault_df[f"{s}_cpu"].values)) - float(np.mean(pre_df[f"{s}_cpu"].values)))
                if s_max >= 75.0 or s_diff >= 10.0:
                    bleed.append({"service": s, "max_cpu": round(s_max, 2), "mean_diff": round(s_diff, 2)})

            cases_out.append({
                "target": tgt,
                "mem_std": round(mem_std, 4),
                "mem_unique": mem_unique,
                "cpu_std": round(cpu_std, 4),
                "target_max_cpu": round(tgt_max_cpu, 2),
                "target_robust_z": round(tgt_z, 2),
                "target_shifts_ok": tgt_ok,
                "unrelated_bleed": bleed,
                "no_bleed_ok": len(bleed) == 0,
            })
    finally:
        tb.stop()

    cond1 = all(c["mem_std"] > 0.01 and c["mem_unique"] >= 5 for c in cases_out)
    cond2 = all(c["cpu_std"] > 0.1 for c in cases_out)
    cond3 = all(c["target_shifts_ok"] for c in cases_out)
    cond4 = all(c["no_bleed_ok"] for c in cases_out)
    overall = bool(cond1 and cond2 and cond3 and cond4)

    out = {
        "experiment": "E20_sanity_check",
        "machine_specs": _machine_specs(),
        "n_services": len(SERVICE_NAMES_20),
        "cond1_distinct_mem": cond1,
        "cond2_distinct_cpu": cond2,
        "cond3_target_shifts_3of3": cond3,
        "cond4_zero_cross_bleed": cond4,
        "overall_pass": overall,
        "cases": cases_out,
        "wall_s": round(time.perf_counter() - t0, 1),
    }
    (RESULTS / "E20_sanity_check.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=2))
    return overall


def run_collection():
    t0 = time.perf_counter()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    np.random.seed(SEED)
    tb = TestbedManager(SERVICES_20, CALL_EDGES_20)
    tb.start()
    tb.start_traffic(rps=10)
    time.sleep(2.0)

    total = len(SERVICE_NAMES_20) * len(FAULT_TYPES) * REPEATS
    case_log = []
    shifted_count = reset_ok_count = 0
    idx = 0

    try:
        for rep in range(1, REPEATS + 1):
            for svc in SERVICE_NAMES_20:
                for fault in FAULT_TYPES:
                    idx += 1
                    cname = f"e20_{svc}_{fault}_{rep}"
                    tb.reset_all()
                    time.sleep(0.3)
                    pre_df = tb.export_telemetry_table(duration_steps=12, step_interval=0.15)
                    tb.inject_fault(svc, fault, FAULT_VALUES[fault])
                    fault_df = tb.export_telemetry_table(duration_steps=15, step_interval=0.15)
                    tb.reset_fault(svc)
                    time.sleep(0.2)
                    post_df = tb.export_telemetry_table(duration_steps=8, step_interval=0.15)

                    comb = pd.concat([pre_df, fault_df, post_df], ignore_index=True)
                    comb["time"] = range(len(comb))
                    inj = len(pre_df)

                    svc_cols = [c for c in comb.columns if c.startswith(f"{svc}_")]
                    max_z = max(_robust_z(pre_df[c].values, fault_df[c].values) for c in svc_cols)
                    shifted = bool(max_z >= 3.0)
                    shifted_count += int(shifted)

                    rd = [abs(np.median(post_df[c].values) - np.median(pre_df[c].values)) / max(abs(np.median(pre_df[c].values)), abs(np.median(post_df[c].values)), 1e-3) for c in svc_cols]
                    reset_ok = bool(float(np.mean(rd)) <= 0.60 or max(rd) <= 1.0)
                    reset_ok_count += int(reset_ok)

                    pq = OUT_DIR / f"{cname}.parquet"
                    comb.to_parquet(pq)
                    entry = {
                        "case": cname,
                        "target_service": svc,
                        "fault_type": fault,
                        "repeat": rep,
                        "inject_step": inj,
                        "total_steps": len(comb),
                        "max_robust_z": round(max_z, 3),
                        "metric_shifted_z3": shifted,
                        "reset_ok": reset_ok,
                        "file": pq.name,
                        "sha256": _sha256(pq),
                    }
                    case_log.append(entry)
                    with open(INJECTION_LOG, "a") as lf:
                        lf.write(json.dumps({"case": cname, "service": svc, "fault": fault, "repeat": rep, "inject_step": inj}) + "\n")
                    if idx % 50 == 0 or idx == total:
                        el = time.perf_counter() - t0
                        print(f"[{idx}/{total}] {cname} max_z={max_z:.2f} shift={shifted_count}/{idx} ({el/60:.1f}m)")
    finally:
        tb.stop()

    out = {
        "experiment": "E20_600_incident_collection",
        "git_tag": "protocol-v2-multiprocess-freeze",
        "seed": SEED,
        "machine_specs": _machine_specs(),
        "n_services": len(SERVICE_NAMES_20),
        "fault_types": FAULT_TYPES,
        "repeats": REPEATS,
        "total_runs": total,
        "shift_rate": round(shifted_count / total, 4),
        "reset_rate": round(reset_ok_count / total, 4),
        "cases_dir": str(OUT_DIR),
        "case_log": case_log,
        "wall_s": round(time.perf_counter() - t0, 1),
    }
    (RESULTS / "E20_collection_manifest.json").write_text(json.dumps(out, indent=2))
    print(f"DONE {total} cases in {out['wall_s']}s | shift={out['shift_rate']} reset={out['reset_rate']}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--sanity-only", action="store_true")
    args = ap.parse_args()
    if args.sanity_only:
        ok = run_sanity()
        sys.exit(0 if ok else 1)
    run_collection()
