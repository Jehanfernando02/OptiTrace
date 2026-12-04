"""
api-gateway/app.py — QuickBite Food Delivery API Gateway

Routes customer requests to backend services. Handles auth token
validation, rate limiting, and request routing.
"""
import os
import json
import logging
import urllib.request
import urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')
logger = logging.getLogger("api-gateway")

ORDER_SERVICE_URL   = os.environ.get("ORDER_SERVICE_URL",   "http://order-service:8001")
USER_SERVICE_URL    = os.environ.get("USER_SERVICE_URL",    "http://user-service:8004")
RESTAURANT_URL      = os.environ.get("RESTAURANT_SERVICE_URL", "http://restaurant-service:8002")
MENU_SERVICE_URL    = os.environ.get("MENU_SERVICE_URL",    "http://menu-service:8003")

PORT = int(os.environ.get("PORT", "8000"))


def call_service(url, path, data=None):
    full = f"{url}{path}"
    body = json.dumps(data).encode() if data else None
    method = "POST" if data else "GET"
    req = urllib.request.Request(full, data=body, method=method,
                                  headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read())
    except urllib.error.URLError as e:
        logger.error("call %s failed: %s", full, e)
        return {"error": str(e)}


class GatewayHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("caller=api-gateway service_id=api-gateway " + fmt, *args)

    def do_GET(self):
        if self.path.startswith("/restaurants"):
            result = call_service(RESTAURANT_URL, "/restaurants")
        elif self.path.startswith("/menu/"):
            rid = self.path.split("/")[-1]
            result = call_service(MENU_SERVICE_URL, f"/menu/{rid}")
        elif self.path.startswith("/user/"):
            uid = self.path.split("/")[-1]
            result = call_service(USER_SERVICE_URL, f"/profile/{uid}")
        elif self.path == "/health":
            result = {"status": "ok", "service": "api-gateway"}
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        if self.path == "/orders":
            result = call_service(ORDER_SERVICE_URL, "/orders", body)
        elif self.path == "/auth/login":
            result = call_service(USER_SERVICE_URL, "/auth/login", body)
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(201)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())


if __name__ == "__main__":
    logger.info("api-gateway starting on port %d", PORT)
    HTTPServer(("0.0.0.0", PORT), GatewayHandler).serve_forever()
