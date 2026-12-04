"""
restaurant-service/app.py — QuickBite Restaurant Registry

Manages the catalogue of partner restaurants: their details, cuisines,
operating hours, and ratings. Reads restaurant records from a Redis cache
backed by a Postgres datastore. Analytics service is notified of restaurant
events for reporting purposes.
"""
import os, json, logging
from http.server import HTTPServer, BaseHTTPRequestHandler
import urllib.request, urllib.error

logger = logging.getLogger("restaurant-service")
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')

ANALYTICS_URL = os.environ.get("ANALYTICS_SERVICE_URL", "http://analytics-service:8009")
DB_HOST       = os.environ.get("DB_HOST", "restaurant-db")
CACHE_HOST    = os.environ.get("CACHE_HOST", "redis")
PORT          = int(os.environ.get("PORT", "8002"))

RESTAURANTS = [
    {"id": "r1", "name": "Spice Garden", "cuisine": "Indian", "rating": 4.5},
    {"id": "r2", "name": "Burger Palace", "cuisine": "American", "rating": 4.2},
    {"id": "r3", "name": "Sakura Sushi", "cuisine": "Japanese", "rating": 4.7},
]


def call(url, path, data):
    req = urllib.request.Request(f"{url}{path}", json.dumps(data).encode(),
                                  {"Content-Type": "application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=3)
    except Exception:
        pass


class RestaurantHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("service_id=restaurant-service " + fmt, *args)

    def do_GET(self):
        if self.path == "/restaurants":
            self._ok(RESTAURANTS)
        elif self.path.startswith("/restaurants/"):
            rid = self.path.split("/")[-1]
            found = [r for r in RESTAURANTS if r["id"] == rid]
            self._ok(found[0] if found else {})
        elif self.path == "/health":
            self._ok({"status": "ok"})
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        if self.path == "/restaurants":
            # Notify analytics of new restaurant registration (code-only edge, not in compose)
            call(ANALYTICS_URL, "/events", {"event": "restaurant_registered", "data": body})
            RESTAURANTS.append(body)
            self._ok({"status": "registered"}, 201)
        else:
            self.send_response(404); self.end_headers()

    def _ok(self, data, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    logger.info("restaurant-service starting on port %d", PORT)
    HTTPServer(("0.0.0.0", PORT), RestaurantHandler).serve_forever()
