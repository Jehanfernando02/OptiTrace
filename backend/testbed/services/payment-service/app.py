"""
payment-service/app.py — QuickBite Payment Processing

Charges customers using their stored payment method. Integrates with an
external payment gateway (Stripe-compatible API). Writes a payment record
to the payments Postgres database on each transaction.

This is a financial-critical service — every failure must be logged with
a transaction reference for reconciliation.
"""
import os, json, logging, uuid
from http.server import HTTPServer, BaseHTTPRequestHandler

logger = logging.getLogger("payment-service")
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')

PAYMENT_GATEWAY_URL = os.environ.get("PAYMENT_GATEWAY_URL", "https://gateway.stripe.example.com")
DB_HOST             = os.environ.get("DB_HOST", "payments-db")
DB_PORT             = os.environ.get("DB_PORT", "5432")
PORT                = int(os.environ.get("PORT", "8005"))


class PaymentHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("service_id=payment-service " + fmt, *args)

    def do_GET(self):
        if self.path == "/health":
            self._ok({"status": "ok", "gateway": PAYMENT_GATEWAY_URL})
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        if self.path == "/charge":
            ref = str(uuid.uuid4())
            amount = body.get("amount", 0)
            customer = body.get("customer_id", "unknown")
            order_id = body.get("order_id", "unknown")
            # Simulate gateway call + DB write
            logger.info("charge order=%s customer=%s amount=%.2f ref=%s db=%s:%s gateway=%s",
                        order_id, customer, amount, ref, DB_HOST, DB_PORT, PAYMENT_GATEWAY_URL)
            self._ok({"ref": ref, "status": "charged", "amount": amount}, 200)
        elif self.path == "/refund":
            ref = str(uuid.uuid4())
            self._ok({"ref": ref, "status": "refunded"}, 200)
        else:
            self.send_response(404); self.end_headers()

    def _ok(self, data, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    logger.info("payment-service starting on port %d", PORT)
    HTTPServer(("0.0.0.0", PORT), PaymentHandler).serve_forever()
