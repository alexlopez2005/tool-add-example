# A minimal HTTP server that exposes three tools: add, multiply and convert (currency).
# It uses only the Python standard library.

import json
import math
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# Load KEY=value lines from the .env file next to this script, if there is one.
# Variables already set in the environment take priority.
env_file = Path(__file__).with_name(".env")
if env_file.exists():
    for line in env_file.read_text().splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))

# The currency conversion API on RapidAPI
RAPIDAPI_HOST = "currency-conversion-and-exchange-rates.p.rapidapi.com"

# The arithmetic tools: each endpoint maps to the function that computes the result
TOOLS = {
    "/add": lambda a, b: a + b,
    "/multiply": lambda a, b: a * b,
}

# Checks the input of /convert and returns the cleaned values
def read_conversion(data):
    source, target, amount = data["from"], data["to"], data["amount"]
    for code in (source, target):
        if not (isinstance(code, str) and len(code) == 3 and code.isascii() and code.isalpha()):
            raise ValueError("currency codes must be 3 letters")
    if isinstance(amount, bool) or not isinstance(amount, (int, float)):
        raise TypeError("amount must be a number")
    if not (math.isfinite(amount) and amount > 0):
        raise ValueError("amount must be greater than zero")
    return source.upper(), target.upper(), amount

# Asks the external API to convert an amount from one currency to another
def convert(source, target, amount):
    key = os.environ.get("RAPIDAPI_KEY")
    if not key:
        raise RuntimeError("RAPIDAPI_KEY is not set")
    query = urlencode({"from": source, "to": target, "amount": amount})
    request = Request(
        f"https://{RAPIDAPI_HOST}/convert?{query}",
        headers={
            "x-rapidapi-host": RAPIDAPI_HOST,
            "x-rapidapi-key": key,
            "User-Agent": "tool-server",
        },
    )
    # The timeout stops the server from waiting forever
    with urlopen(request, timeout=10) as response:
        data = json.load(response)
    if not data.get("success"):
        raise RuntimeError("the currency API rejected the request")
    return {"from": source, "to": target, "amount": amount,
            "rate": data["info"]["rate"], "result": data["result"]}

# Handles each incoming HTTP request
class Handler(BaseHTTPRequestHandler):
    # Called automatically for every POST request
    def do_POST(self):
        # Only the endpoints listed in TOOLS are available
        tool = TOOLS.get(self.path)
        if tool is None and self.path != "/convert":
            self.send_error(404, "Invalid tool")
            return
        # Read and validate the input
        try:
            # Content-Length says how many bytes to read from the request body
            length = int(self.headers.get("Content-length", 0))
            data = json.loads(self.rfile.read(length))
            if self.path == "/convert":
                self.do_convert(data)
                return
            a, b = data["a"], data["b"]
            if not all(isinstance(x, (int, float)) for x in (a,b)):
                raise TypeError("a and b must be numbers")
        except (ValueError, KeyError, TypeError):
            self.send_error(400, "invalid or missing input values")
            return

        self.send_json(200, {"result": tool(a, b)})

    # Handles /convert. Invalid input raises an error that do_POST turns into a 400.
    def do_convert(self, data):
        source, target, amount = read_conversion(data)
        try:
            answer = convert(source, target, amount)
        except RuntimeError as error:
            self.send_json(502, {"error": str(error)})
        except (OSError, ValueError, KeyError, TypeError) as error:
            # No network, wrong key, quota used up or an unexpected response
            status = getattr(error, "code", None)
            detail = f" (HTTP {status})" if status else ""
            self.send_json(502, {"error": "the currency API request failed" + detail})
        else:
            self.send_json(200, answer)

    # Sends a JSON response
    def send_json(self, status, content):
        body = json.dumps(content).encode()
        # Send the status code, then the headers, then the body
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

# Listen on port 9000 until the process is stopped. By default only this machine
# can connect, which protects your API quota. Docker sets HOST=0.0.0.0.
HTTPServer((os.environ.get("HOST", "127.0.0.1"), 9000), Handler).serve_forever()
