"""
notification-service/app.py — QuickBite Customer Notification Service

Sends order status updates to customers via email and SMS.
Triggered by other services (mainly order-service) via POST /notify.
Stateless — no database. Uses an external email/SMS gateway.
"""
import os, json, logging
from http.server import HTTPServer, BaseHTTPRequestHandler

logger = logging.getLogger("notification-service")
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')

EMAIL_GATEWAY = os.environ.get("EMAIL_GATEWAY_URL", "https://api.sendgrid.example.com")
SMS_GATEWAY   = os.environ.get("SMS_GATEWAY_URL",   "https://api.twilio.example.com")
PORT          = int(os.environ.get("PORT", "8006"))


class NotifyHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("service_id=notification-service " + fmt, *args)

    def do_GET(self):
        if self.path == "/health":
            self._ok({"status": "ok", "channels": ["email", "sms"]})
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        if self.path == "/notify":
            customer_id = body.get("customer_id", "unknown")
            order_id    = body.get("order_id", "unknown")
            event       = body.get("event", "update")
            rider       = body.get("rider", "")
            # Send email + SMS (simulated)
            logger.info("notify customer=%s order=%s event=%s rider=%s email_gw=%s sms_gw=%s",
                        customer_id, order_id, event, rider, EMAIL_GATEWAY, SMS_GATEWAY)
            self._ok({"sent": True, "channels": ["email", "sms"]})
        else:
            self.send_response(404); self.end_headers()

    def _ok(self, data, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    logger.info("notification-service starting on port %d", PORT)
    HTTPServer(("0.0.0.0", PORT), NotifyHandler).serve_forever()
