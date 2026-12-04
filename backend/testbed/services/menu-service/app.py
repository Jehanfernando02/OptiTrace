"""
menu-service/app.py — QuickBite Menu & Item Catalogue

Stores and serves menu items, pricing, and availability per restaurant.
Validates items in an order before checkout begins.
No description in README (deliberate: used to test needs_human field).
"""
import os, json, logging
from http.server import HTTPServer, BaseHTTPRequestHandler

logger = logging.getLogger("menu-service")
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')

DB_HOST = os.environ.get("DB_HOST", "menu-db")
PORT    = int(os.environ.get("PORT", "8003"))

MENUS = {
    "r1": [{"id": "m1", "name": "Butter Chicken", "price": 12.99, "available": True}],
    "r2": [{"id": "m2", "name": "Classic Burger",  "price": 9.99,  "available": True}],
    "r3": [{"id": "m3", "name": "Salmon Roll",     "price": 14.99, "available": True}],
}


class MenuHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("service_id=menu-service " + fmt, *args)

    def do_GET(self):
        if self.path.startswith("/menu/"):
            rid = self.path.split("/")[-1]
            self._ok(MENUS.get(rid, []))
        elif self.path == "/health":
            self._ok({"status": "ok"})
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        if self.path == "/validate":
            # Validate item IDs exist
            all_ids = {i["id"] for items in MENUS.values() for i in items}
            raw_items = body.get("items", [])
            item_ids = [i["id"] if isinstance(i, dict) and "id" in i else i for i in raw_items]
            invalid = [i for i in item_ids if i not in all_ids]
            self._ok({"valid": not invalid, "invalid": invalid})
        else:
            self.send_response(404); self.end_headers()

    def _ok(self, data, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    logger.info("menu-service starting on port %d (db=%s)", PORT, DB_HOST)
    HTTPServer(("0.0.0.0", PORT), MenuHandler).serve_forever()
