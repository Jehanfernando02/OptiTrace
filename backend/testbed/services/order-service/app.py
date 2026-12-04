"""
order-service/app.py — QuickBite Order Management Service

Core transactional service. Accepts new orders, validates items with
menu-service, charges customers via payment-service, triggers delivery
assignment, and notifies the customer. Persists orders to Postgres.
"""
import os
import json
import logging
import uuid
import urllib.request
import urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')
logger = logging.getLogger("order-service")

PAYMENT_SERVICE_URL      = os.environ.get("PAYMENT_SERVICE_URL",      "http://payment-service:8005")
NOTIFICATION_SERVICE_URL = os.environ.get("NOTIFICATION_SERVICE_URL", "http://notification-service:8006")
DELIVERY_SERVICE_URL     = os.environ.get("DELIVERY_SERVICE_URL",     "http://delivery-service:8007")
MENU_SERVICE_URL         = os.environ.get("MENU_SERVICE_URL",         "http://menu-service:8003")
DB_HOST                  = os.environ.get("DB_HOST",                  "orders-db")
DB_PORT                  = os.environ.get("DB_PORT",                  "5432")
PORT                     = int(os.environ.get("PORT", "8001"))


def call(url, path, data=None):
    full = f"{url}{path}"
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(full, data=body, method="POST" if data else "GET",
                                  headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return json.loads(r.read())
    except urllib.error.URLError as e:
        return {"error": str(e)}


class OrderHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("caller=order-service service_id=order-service " + fmt, *args)

    def do_GET(self):
        if self.path == "/health":
            self._respond({"status": "ok", "service": "order-service"}, 200)
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        if self.path != "/orders":
            self.send_response(404); self.end_headers(); return

        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}

        # 1. Validate menu items
        items = body.get("items", [])
        menu_check = call(MENU_SERVICE_URL, "/validate", {"items": items})
        if menu_check.get("error"):
            self._respond({"error": "menu validation failed"}, 400); return

        order_id = str(uuid.uuid4())

        # 2. Charge the customer
        payment = call(PAYMENT_SERVICE_URL, "/charge",
                       {"order_id": order_id, "amount": body.get("total", 0),
                        "customer_id": body.get("customer_id")})
        if payment.get("error"):
            self._respond({"error": "payment failed"}, 402); return

        # 3. Assign delivery
        delivery = call(DELIVERY_SERVICE_URL, "/assign",
                        {"order_id": order_id, "restaurant_id": body.get("restaurant_id"),
                         "address": body.get("delivery_address")})

        # 4. Notify customer (fire-and-forget style)
        call(NOTIFICATION_SERVICE_URL, "/notify",
             {"customer_id": body.get("customer_id"), "order_id": order_id,
              "event": "order_confirmed", "rider": delivery.get("rider_id")})

        logger.info("order_id=%s status=created db=%s:%s", order_id, DB_HOST, DB_PORT)
        self._respond({"order_id": order_id, "status": "confirmed",
                       "payment_ref": payment.get("ref"),
                       "rider": delivery.get("rider_id")}, 201)

    def _respond(self, data, code):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    logger.info("order-service starting on port %d (db=%s:%s)", PORT, DB_HOST, DB_PORT)
    HTTPServer(("0.0.0.0", PORT), OrderHandler).serve_forever()
