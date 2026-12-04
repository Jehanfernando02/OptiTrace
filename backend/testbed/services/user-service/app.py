"""
user-service/app.py — QuickBite User Account & Authentication Service

Manages customer accounts, profiles, saved addresses, and login sessions.
Issues JWT tokens on successful login. Stores user records in Postgres.
"""
import os, json, logging, uuid
from http.server import HTTPServer, BaseHTTPRequestHandler

logger = logging.getLogger("user-service")
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(levelname)s %(message)s')

DB_HOST  = os.environ.get("DB_HOST", "users-db")
DB_PORT  = os.environ.get("DB_PORT", "5432")
PORT     = int(os.environ.get("PORT", "8004"))

USERS = {
    "u1": {"name": "Alice Smith",  "email": "alice@example.com",  "phone": "+44 7700 900000"},
    "u2": {"name": "Bob Johnson",  "email": "bob@example.com",    "phone": "+44 7700 900001"},
}


class UserHandler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        logger.info("service_id=user-service " + fmt, *args)

    def do_GET(self):
        if self.path.startswith("/profile/"):
            uid = self.path.split("/")[-1]
            profile = USERS.get(uid, {})
            self._ok(profile if profile else {"error": "not found"}, 200 if profile else 404)
        elif self.path == "/health":
            self._ok({"status": "ok", "db": f"{DB_HOST}:{DB_PORT}"})
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length)) if length else {}
        if self.path == "/auth/login":
            email = body.get("email", "")
            token = str(uuid.uuid4())
            logger.info("login email=%s token_issued=%s db=%s:%s", email, token[:8], DB_HOST, DB_PORT)
            self._ok({"token": token, "expires_in": 3600})
        elif self.path == "/users":
            uid = f"u{len(USERS)+1}"
            USERS[uid] = body
            self._ok({"user_id": uid}, 201)
        else:
            self.send_response(404); self.end_headers()

    def _ok(self, data, code=200):
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())


if __name__ == "__main__":
    logger.info("user-service starting on port %d (db=%s:%s)", PORT, DB_HOST, DB_PORT)
    HTTPServer(("0.0.0.0", PORT), UserHandler).serve_forever()
