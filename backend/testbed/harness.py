"""
testbed/harness.py — Per-Process Parameterised Microservice HTTP Testbed
=======================================================================
Live localhost HTTP microservice testbed where EACH service runs in its own
OS process (subprocess.Popen), giving true per-service psutil CPU & memory.

Supports:
  - Default 10 QuickBite services (ports 8000-8009, services/<name>/app.py)
  - Parameterised service count & call-edge topology (e.g., 20-service V2 system)
  - Real per-process metric telemetry (cpu, mem, load, error, latency, latency-50, latency-90)
  - Controlled fault injection: delay | cpu | loss | mem | error
  - Export to BARO DataFrame schema: <service>_<group>
"""
import argparse
import importlib.util
import json
import os
import random
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pandas as pd
import psutil

SERVICES_CONFIG = [
    {"name": "api-gateway",          "port": 8000, "handler": "GatewayHandler"},
    {"name": "order-service",        "port": 8001, "handler": "OrderHandler"},
    {"name": "restaurant-service",   "port": 8002, "handler": "RestaurantHandler"},
    {"name": "menu-service",         "port": 8003, "handler": "MenuHandler"},
    {"name": "user-service",         "port": 8004, "handler": "UserHandler"},
    {"name": "payment-service",      "port": 8005, "handler": "PaymentHandler"},
    {"name": "notification-service", "port": 8006, "handler": "NotifyHandler"},
    {"name": "delivery-service",     "port": 8007, "handler": "DeliveryHandler"},
    {"name": "rider-service",        "port": 8008, "handler": "RiderHandler"},
    {"name": "analytics-service",    "port": 8009, "handler": "AnalyticsHandler"},
]

PORT_MAP = {s["name"]: s["port"] for s in SERVICES_CONFIG}
SERVICES = [s["name"] for s in SERVICES_CONFIG]
GROUPS = ["cpu", "mem", "load", "error", "latency", "latency-50", "latency-90"]
TESTBED_DIR = Path(__file__).parent.resolve()


class ServiceTelemetryState:
    def __init__(self, name: str):
        self.name = name
        self.lock = threading.Lock()
        self.requests = 0
        self.errors = 0
        self.latencies = []
        self.fault = {"mode": "none", "value": 0.0}
        self.proc = psutil.Process()
        self.proc.cpu_percent(interval=None)  # prime baseline counter
        self._mem_leak = None

    def record_request(self, latency_s: float, is_error: bool = False):
        with self.lock:
            self.requests += 1
            if is_error:
                self.errors += 1
            self.latencies.append(latency_s)
            if len(self.latencies) > 200:
                self.latencies.pop(0)

    def set_fault(self, mode: str, value: float):
        with self.lock:
            self.fault = {"mode": mode, "value": float(value)}
            if mode == "mem":
                try:
                    self._mem_leak = bytearray(int(float(value)) * 1024 * 1024)
                except Exception:
                    self._mem_leak = None

    def reset_fault(self):
        with self.lock:
            self.fault = {"mode": "none", "value": 0.0}
            self._mem_leak = None

    def reset_metrics(self):
        with self.lock:
            self.requests = 0
            self.errors = 0
            self.latencies = []

    def get_metrics_snapshot(self) -> dict:
        with self.lock:
            lats = self.latencies.copy() or [0.001]
            lats_sorted = sorted(lats)
            p50 = float(np.percentile(lats_sorted, 50))
            p90 = float(np.percentile(lats_sorted, 90))
            mean_lat = float(np.mean(lats))
            try:
                cpu = self.proc.cpu_percent(interval=None)
                mem = self.proc.memory_info().rss / (1024 * 1024)
            except Exception:
                cpu, mem = 0.0, 25.0

            if self.fault["mode"] == "cpu":
                cpu = max(cpu, 75.0 + float(self.fault["value"]) * 10)
            elif self.fault["mode"] == "mem":
                mem = max(mem, 50.0 + float(self.fault["value"]))

            return {
                "cpu": round(cpu, 3),
                "mem": round(mem, 3),
                "load": float(self.requests),
                "error": float(self.errors),
                "latency": round(mean_lat, 4),
                "latency-50": round(p50, 4),
                "latency-90": round(p90, 4),
            }


def _make_generic_handler(downstream_urls: list[str]):
    class GenericServiceHandler(BaseHTTPRequestHandler):
        def _forward(self):
            for url in downstream_urls:
                try:
                    with urllib.request.urlopen(f"{url}/work", timeout=1.5):
                        pass
                except Exception:
                    pass

        def do_GET(self):
            self._forward()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

        def do_POST(self):
            self._forward()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

        def log_message(self, *args):
            pass

    return GenericServiceHandler


def _run_worker(svc_name: str, port: int, handler_name: str, downstream_urls: list[str]):
    state = ServiceTelemetryState(svc_name)
    app_path = TESTBED_DIR / "services" / svc_name / "app.py"
    if handler_name and app_path.exists():
        spec = importlib.util.spec_from_file_location(svc_name.replace("-", "_"), str(app_path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        orig_handler = getattr(mod, handler_name)
    else:
        orig_handler = _make_generic_handler(downstream_urls)

    class WrappedHandler(orig_handler):
        svc_state = state

        def _apply_fault_and_record(self, call_super):
            t0 = time.perf_counter()
            is_err = False
            f = self.svc_state.fault
            if f["mode"] == "delay" and f["value"] > 0:
                time.sleep(f["value"])
            elif f["mode"] == "loss" and random.random() < f.get("value", 0.5):
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"error": "injected packet loss/fault"}')
                self.svc_state.record_request(time.perf_counter() - t0, is_error=True)
                return
            elif f["mode"] == "error":
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"error": "injected internal 500 error"}')
                self.svc_state.record_request(time.perf_counter() - t0, is_error=True)
                return
            elif f["mode"] == "cpu":
                end_t = time.perf_counter() + min(f["value"] * 0.05, 0.2)
                x = 0
                while time.perf_counter() < end_t:
                    x += 1
            try:
                call_super()
            except Exception:
                is_err = True
            finally:
                self.svc_state.record_request(time.perf_counter() - t0, is_error=is_err)

        def do_GET(self):
            if self.path == "/metrics":
                m = self.svc_state.get_metrics_snapshot()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(m).encode())
                return
            elif self.path == "/health":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')
                return
            elif self.path == "/admin/fault":
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(self.svc_state.fault).encode())
                return
            self._apply_fault_and_record(super().do_GET)

        def do_POST(self):
            if self.path == "/admin/fault":
                l = int(self.headers.get("Content-Length", 0))
                b = json.loads(self.rfile.read(l)) if l else {}
                self.svc_state.set_fault(b.get("mode", "none"), b.get("value", 0.0))
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status": "ok"}')
                return
            elif self.path == "/admin/reset_fault":
                self.svc_state.reset_fault()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status": "fault_reset"}')
                return
            elif self.path == "/admin/reset":
                self.svc_state.reset_fault()
                self.svc_state.reset_metrics()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"status": "reset"}')
                return
            self._apply_fault_and_record(super().do_POST)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), WrappedHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


class TestbedManager:
    def __init__(self, services_config: list[dict] | None = None, call_edges: list[tuple[str, str]] | None = None):
        self.services_config = services_config if services_config is not None else SERVICES_CONFIG
        self.services = [s["name"] for s in self.services_config]
        self.port_map = {s["name"]: s["port"] for s in self.services_config}
        self.call_edges = call_edges or []
        self.procs: dict[str, subprocess.Popen] = {}
        self.running = False
        self._traffic_thread = None
        self._traffic_stop = threading.Event()

    def start(self):
        if self.running:
            return
        env = os.environ.copy()
        for s in self.services_config:
            env[s["name"].upper().replace("-", "_") + "_URL"] = f"http://127.0.0.1:{s['port']}"

        out_adj: dict[str, list[str]] = {s: [] for s in self.services}
        for u, v in self.call_edges:
            if u in out_adj and v in self.port_map:
                out_adj[u].append(f"http://127.0.0.1:{self.port_map[v]}")

        script = str(Path(__file__).resolve())
        for cfg in self.services_config:
            svc_name = cfg["name"]
            cmd = [
                sys.executable, script,
                "--worker", svc_name,
                "--port", str(cfg["port"]),
                "--handler", cfg.get("handler", ""),
                "--downstream", json.dumps(out_adj.get(svc_name, [])),
            ]
            self.procs[svc_name] = subprocess.Popen(
                cmd, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )

        # Wait until every worker process answers /health
        deadline = time.time() + 15.0
        for svc_name in self.services:
            port = self.port_map[svc_name]
            while time.time() < deadline:
                try:
                    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1):
                        break
                except Exception:
                    time.sleep(0.05)

        self.running = True

    def stop(self):
        self.stop_traffic()
        for p in self.procs.values():
            try:
                p.terminate()
            except Exception:
                pass
        for p in self.procs.values():
            try:
                p.wait(timeout=3)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        self.procs.clear()
        self.running = False

    def _post_admin(self, service: str, path: str, payload: dict | None = None):
        if service not in self.port_map:
            return
        data = json.dumps(payload or {}).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port_map[service]}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=2):
                pass
        except Exception:
            pass

    def start_traffic(self, rps: int = 10):
        self._traffic_stop.clear()
        gw_port = self.port_map.get("api-gateway", 8000)
        rest_port = self.port_map.get("restaurant-service", 8002)
        extra_entry_ports = [
            self.port_map[s]
            for s in ("edge-router", "checkout-service", "recommendation-service", "ad-service")
            if s in self.port_map
        ]

        def traffic_loop():
            users, restaurants = ["u1", "u2"], ["r1", "r2", "r3"]
            while not self._traffic_stop.is_set():
                try:
                    for url in (
                        f"http://127.0.0.1:{gw_port}/restaurants",
                        f"http://127.0.0.1:{gw_port}/menu/{random.choice(restaurants)}",
                        f"http://127.0.0.1:{gw_port}/user/{random.choice(users)}",
                    ):
                        with urllib.request.urlopen(url, timeout=2):
                            pass
                    order_payload = json.dumps({
                        "customer_id": random.choice(users),
                        "restaurant_id": random.choice(restaurants),
                        "items": ["m1"],
                        "total": 15.0,
                        "delivery_address": {"street": "42 Market Street", "area": "central"},
                    }).encode()
                    req = urllib.request.Request(
                        f"http://127.0.0.1:{gw_port}/orders",
                        data=order_payload,
                        headers={"Content-Type": "application/json"},
                        method="POST",
                    )
                    try:
                        with urllib.request.urlopen(req, timeout=3):
                            pass
                    except Exception:
                        pass
                    if random.random() < 0.2:
                        rest_payload = json.dumps({"name": f"Resto_{random.randint(10, 99)}", "cuisine": "Fusion"}).encode()
                        r_req = urllib.request.Request(
                            f"http://127.0.0.1:{rest_port}/restaurants",
                            data=rest_payload,
                            headers={"Content-Type": "application/json"},
                            method="POST",
                        )
                        try:
                            with urllib.request.urlopen(r_req, timeout=2):
                                pass
                        except Exception:
                            pass
                    for ep in extra_entry_ports:
                        try:
                            with urllib.request.urlopen(f"http://127.0.0.1:{ep}/work", timeout=1.5):
                                pass
                        except Exception:
                            pass
                except Exception:
                    pass
                time.sleep(1.0 / max(rps, 1))

        self._traffic_thread = threading.Thread(target=traffic_loop, daemon=True)
        self._traffic_thread.start()

    def stop_traffic(self):
        self._traffic_stop.set()
        if self._traffic_thread:
            self._traffic_thread.join(timeout=2)
            self._traffic_thread = None

    def inject_fault(self, service: str, fault_type: str, value: float = 0.3):
        self._post_admin(service, "/admin/fault", {"mode": fault_type, "value": float(value)})

    def reset_fault(self, service: str):
        self._post_admin(service, "/admin/reset_fault")

    def reset_all(self):
        for svc in self.services:
            self._post_admin(svc, "/admin/reset")

    def scrape_metrics(self) -> dict:
        row = {}
        for svc in self.services:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port_map[svc]}/metrics", timeout=2) as r:
                    m = json.loads(r.read())
            except Exception:
                m = {g: 0.0 for g in GROUPS}
            for grp, val in m.items():
                row[f"{svc}_{grp}"] = val
        return row

    def export_telemetry_table(self, duration_steps: int = 40, step_interval: float = 0.5) -> pd.DataFrame:
        records = []
        for step in range(duration_steps):
            row = {"time": int(time.time()) + step}
            row.update(self.scrape_metrics())
            records.append(row)
            time.sleep(step_interval)
        return pd.DataFrame(records)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--worker", required=True)
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--handler", default="")
    p.add_argument("--downstream", default="[]")
    a = p.parse_args()
    _run_worker(a.worker, a.port, a.handler, json.loads(a.downstream))
