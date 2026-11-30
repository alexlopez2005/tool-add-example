import json
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/add":
            self.send_error(404, "Invalid tool")
            return
        try:
            length = int(self.headers.get("Content-length", 0))
            data = json.loads(self.rfile.read(length))
            a, b = data["a"], data["b"]
            if not all(isinstance(x, (int, float)) for x in (a,b)):
                raise TypeError("a and b must be numbers")
        except (ValueError, KeyError, TypeError):
            self.send_error(400, "expecting JSON with a and b numeric values")
            return

        body = json.dumps({"result": a + b}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

HTTPServer(("0.0.0.0", 9000), Handler).serve_forever()