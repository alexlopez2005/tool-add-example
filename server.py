# A minimal HTTP server that exposes two tools: adding and multiplying two numbers.
# It uses only the Python standard library.

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

# Available tools: each endpoint maps to the function that computes the result
TOOLS = {
    "/add": lambda a, b: a + b,
    "/multiply": lambda a, b: a * b,
}

# Handles each incoming HTTP request
class Handler(BaseHTTPRequestHandler):
    # Called automatically for every POST request
    def do_POST(self):
        # Only the endpoints listed in TOOLS are available
        tool = TOOLS.get(self.path)
        if tool is None:
            self.send_error(404, "Invalid tool")
            return
        # Read and validate the input
        try:
            # Content-Length says how many bytes to read from the request body
            length = int(self.headers.get("Content-length", 0))
            data = json.loads(self.rfile.read(length))
            a, b = data["a"], data["b"]
            if not all(isinstance(x, (int, float)) for x in (a,b)):
                raise TypeError("a and b must be numbers")
        except (ValueError, KeyError, TypeError):
            self.send_error(400, "expecting JSON with a and b numeric values")
            return

        # Build the JSON response
        body = json.dumps({"result": tool(a, b)}).encode()
        # Send the status code, then the headers, then the body
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

# Listen on port 9000 on all network interfaces until the process is stopped.
# 0.0.0.0 lets Docker forward connections into the container.
HTTPServer(("0.0.0.0", 9000), Handler).serve_forever()