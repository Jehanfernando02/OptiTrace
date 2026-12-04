"""
rider-service/app.py — QuickBite Rider Management

Maintains the pool of delivery riders. Tracks availability, location,
and current assignments. Returns an available rider for a given area.
"""
import os, json, logging, random
from http.server import HTTPServer, BaseHTTPRequestHandler

logger = logging.getLogger("rider-service")
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')

DB_HOST = os.environ.get("DB_HOST", "riders-db")
PORT    = int(os.environ.get("PORT", "8008"))

RIDERS = [
    {"id": "r001", "name": "Carlos M.", "status": "available", "area": "central"},
    {"id": "r002", "name": "Priya K.",  "status": "available", "area": "north"},
    {"id": "r003", "name": "James L.",  "status": "on_delivery","area": "central"},
    {"id": "r004", "name": "Fatima A.", "status": "available", "area": "south"},
]


class RiderHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("service_id=rider-service " + fmt, *args)

    def do_GET(self):
        if self.path == "/riders":
            self._ok(RIDERS)
        elif self.path == "/health":
            self._ok({"status": "ok", "db": DB_HOST})
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        if self.path == "/available":
            area = body.get("area", "central")
            available = [r for r in RIDERS if r["status"] == "available"]
            if available:
                rider = random.choice(available)
                logger.info("rider_assigned id=%s area=%s", rider["id"], area)
                self._ok({"rider_id": rider["id"], "name": rider["name"]})
            else:
                self._ok({"rider_id": None, "message": "no riders available"}, 503)
        else:
            self.send_response(404); self.end_headers()

    def _ok(self, data, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    logger.info("rider-service starting on port %d (db=%s)", PORT, DB_HOST)
    HTTPServer(("0.0.0.0", PORT), RiderHandler).serve_forever()
