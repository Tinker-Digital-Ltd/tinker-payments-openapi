import copy
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlsplit

cases = json.loads((Path(__file__).resolve().parents[2] / "fixtures" / "merchant-lifecycle.json").read_text())["gateway"]["cases"]
by_operation = {}
for case in cases:
    by_operation.setdefault(case["operation"], []).append(case)

query = by_operation["queryPayment"][0]
for reference, status in (("PAY-done", "completed"), ("PAY-new", "brand_new")):
    variant = copy.deepcopy(query)
    variant["body"]["reference"] = reference
    variant["response"]["data"]["status"] = status
    by_operation["queryPayment"].append(variant)


def matches(case, body):
    return all(body.get(key) == value for key, value in (case["body"] or {}).items() if key in ("gateway", "reference"))


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        raw = json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        self.serve("GET", {})

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        self.serve("POST", dict(json.loads(raw)) if raw.startswith("{") else {})

    def serve(self, method, body):
        path = urlsplit(self.path).path
        if path.endswith("/auth/token"):
            return self.reply(200, {"success": True, "data": {"token": "token", "expires_in": 3600}})
        for case in cases:
            if method == case["method"] and path.endswith("/" + case["path"].split("?")[0]):
                pool = [c for c in by_operation[case["operation"]] if matches(c, body)]
                if pool:
                    return self.reply(pool[0]["status"], pool[0]["response"])
        self.reply(404, {"success": False, "error": {"code": "NOT_FOUND", "message": "no fixture row"}})

    def log_message(self, *_):
        pass


server = HTTPServer(("127.0.0.1", 0), Handler)
Path(sys.argv[1]).write_text(str(server.server_port))
server.serve_forever()
