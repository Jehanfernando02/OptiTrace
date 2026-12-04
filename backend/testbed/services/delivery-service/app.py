"""
delivery-service/app.py — QuickBite Delivery Dispatch

Assigns and tracks delivery riders for active orders. Connects to
rider-service to find available riders, then monitors delivery progress.
Updates order status in real time.
"""
import os, json, logging, uuid
import urllib.request, urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler

logger = logging.getLogger("delivery-service")
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')

RIDER_SERVICE_URL = os.environ.get("RIDER_SERVICE_URL", "http://rider-service:8008")
PORT              = int(os.environ.get("PORT", "8007"))


def call(url, path, data=None):
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(f"{url}{path}", data=body,
                                  headers={"Content-Type": "application/json"},
                                  method="POST" if data else "GET")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())
    except Exception as e:
        return {"error": str(e)}


class DeliveryHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("service_id=delivery-service " + fmt, *args)

    def do_GET(self):
        if self.path == "/health":
            self._ok({"status": "ok"})
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        if self.path == "/assign":
            # Find an available rider
            addr = body.get("address", {})
            area = addr.get("area", "central") if isinstance(addr, dict) else "central"
            riders = call(RIDER_SERVICE_URL, "/available",
                         {"area": area})
            rider_id = riders.get("rider_id", "unassigned")
            delivery_id = str(uuid.uuid4())
            logger.info("order=%s assigned rider=%s", body.get("order_id"), rider_id)
            self._ok({"delivery_id": delivery_id, "rider_id": rider_id, "eta_minutes": 25}, 201)
        else:
            self.send_response(404); self.end_headers()

    def _ok(self, data, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    logger.info("delivery-service starting on port %d", PORT)
    HTTPServer(("0.0.0.0", PORT), DeliveryHandler).serve_forever()
