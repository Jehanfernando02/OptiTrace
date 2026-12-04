"""
analytics-service/app.py — QuickBite Fraud Detection & Business Intelligence

MISLEADING NAME: Despite being called "analytics", this service is primarily
responsible for real-time fraud detection on orders and payments, not just
business reporting. It flags suspicious orders before payment is processed.

This is intentional testbed imperfection — the name "analytics" does not
convey the criticality of the fraud detection function.
"""
import os, json, logging
from http.server import HTTPServer, BaseHTTPRequestHandler

logger = logging.getLogger("analytics-service")
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')

PORT     = int(os.environ.get("PORT", "8009"))
DB_HOST  = os.environ.get("DB_HOST", "analytics-db")

FRAUD_RULES = [
    lambda o: o.get("total", 0) > 500,           # large order
    lambda o: o.get("new_account", False),         # brand new account placing high-value order
    lambda o: o.get("delivery_address", {}).get("country", "GB") != "GB",  # international
]


class AnalyticsHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("service_id=analytics-service " + fmt, *args)

    def do_GET(self):
        if self.path == "/health":
            self._ok({"status": "ok", "mode": "fraud_detection_and_bi"})
        elif self.path == "/metrics/summary":
            self._ok({"total_orders_today": 142, "avg_value": 18.50, "fraud_flags_today": 3})
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        if self.path == "/events":
            # Receive events from other services (e.g. restaurant registered)
            logger.info("event received type=%s", body.get("event", "unknown"))
            self._ok({"recorded": True})
        elif self.path == "/fraud/check":
            flags = [i for i, rule in enumerate(FRAUD_RULES) if rule(body)]
            risk = "high" if len(flags) >= 2 else "low" if not flags else "medium"
            logger.info("fraud_check order=%s risk=%s flags=%s", body.get("order_id"), risk, flags)
            self._ok({"risk": risk, "flags": flags, "block": risk == "high"})
        else:
            self.send_response(404); self.end_headers()

    def _ok(self, data, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    logger.info("analytics-service starting on port %d (actually fraud detection + BI)", PORT)
    HTTPServer(("0.0.0.0", PORT), AnalyticsHandler).serve_forever()
