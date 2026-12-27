# A minimal HTTP server that exposes four tools: add, multiply, convert (currencies)
# and crypto_price (cryptocurrencies). The money providers live in providers.py.
# It uses only the Python standard library.

import json
import math
import os
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import providers

# Load KEY=value lines from the .env file next to this script, if there is one.
# Variables already set in the environment take priority.
env_file = Path(__file__).with_name(".env")
if env_file.exists():
    for line in env_file.read_text().splitlines():
        key, sep, value = line.strip().partition("=")
        if sep and not key.startswith("#"):
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))

# The arithmetic tools: each endpoint maps to the function that computes the result
TOOLS = {
    "/add": lambda a, b: a + b,
    "/multiply": lambda a, b: a * b,
}

# A usable number: an int or a float, but not True/False (Python counts them as
# numbers), and not infinite, NaN or too large to turn into a float
def is_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:            # an int with hundreds of digits
        return False

# A regular currency code: 3 letters, such as EUR
def is_currency(code):
    return isinstance(code, str) and len(code) == 3 and code.isascii() and code.isalpha()

# A cryptocurrency symbol: 2 to 10 letters or digits, such as BTC or USDT
def is_coin(code):
    return isinstance(code, str) and 2 <= len(code) <= 10 and code.isascii() and code.isalnum()

# The money tools: each endpoint maps to the rule for its "from" code and the
# function in providers.py that answers it. "to" is always a regular currency.
MONEY_TOOLS = {
    "/convert": (is_currency, providers.convert),
    "/crypto_price": (is_coin, providers.crypto_price),
}

# Checks the input of a money tool and returns the cleaned values
def read_money_request(data, source_rule):
    source, target, amount = data["from"], data["to"], data["amount"]
    if not (source_rule(source) and is_currency(target)):
        raise ValueError("invalid currency or coin code")
    if not is_number(amount):
        raise TypeError("amount must be a number")
    if not amount > 0:
        raise ValueError("amount must be greater than zero")
    return source.upper(), target.upper(), amount

# Handles each incoming HTTP request
class Handler(BaseHTTPRequestHandler):
    # Called automatically for every POST request
    def do_POST(self):
        # Only the endpoints listed in TOOLS and MONEY_TOOLS are available
        tool = TOOLS.get(self.path)
        money_tool = MONEY_TOOLS.get(self.path)
        if tool is None and money_tool is None:
            self.send_error(404, "Invalid tool")
            return
        # Read and validate the input
        try:
            # Content-Length says how many bytes to read from the request body
            length = int(self.headers.get("Content-length", 0))
            data = json.loads(self.rfile.read(length))
            if money_tool:
                self.do_money(data, *money_tool)
                return
            a, b = data["a"], data["b"]
            if not (is_number(a) and is_number(b)):
                raise TypeError("a and b must be numbers")
        except (ValueError, KeyError, TypeError):
            self.send_error(400, "invalid or missing input values")
            return

        result = tool(a, b)
        # Two valid numbers can still give an infinite result, such as 1e308 * 10
        if not is_number(result):
            self.send_error(400, "the result is too large")
            return
        self.send_json(200, {"result": result})

    # Handles /convert and /crypto_price. Invalid input raises an error that
    # do_POST turns into a 400.
    def do_money(self, data, source_rule, answer_with):
        source, target, amount = read_money_request(data, source_rule)
        try:
            # Tries each provider in providers.py until one answers
            answer = answer_with(source, target, amount)
        except providers.ConversionError as error:
            # Every provider failed: no network, no key, quota used up, unknown code...
            self.send_json(502, {"error": str(error)})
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
        if self.command != "HEAD":       # HEAD requests get the headers only
            self.wfile.write(body)

    # Replaces the standard error page, which is HTML, with a JSON answer such as
    # {"error": "Invalid tool"}, which is easier for programs and the model to read
    def send_error(self, code, message=None, explain=None):
        self.log_error("code %d, message %s", code, message)
        self.close_connection = True
        self.send_json(code, {"error": message or HTTPStatus(code).phrase})

# Listen on port 9000 until the process is stopped. By default only this machine
# can connect, which protects your API quota. Docker sets HOST=0.0.0.0.
HTTPServer((os.environ.get("HOST", "127.0.0.1"), 9000), Handler).serve_forever()
