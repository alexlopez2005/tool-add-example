# Money providers: exchange rates between currencies, and cryptocurrency prices.
# Each provider asks a different API and answers in the same shape, so the tools
# can try them one after another until one works.
# It uses only the Python standard library.
#
# To add a provider: write a function like the ones below and add it to
# PROVIDERS (currencies) or CRYPTO_PROVIDERS (cryptocurrencies).

import json
import math
import os
import time
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# The currency conversion API on RapidAPI (the only one that needs a key)
RAPIDAPI_HOST = "currency-conversion-and-exchange-rates.p.rapidapi.com"

# Two addresses that serve the same free data: a CDN and a mirror
FAWAZ_URLS = (
    "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies",
    "https://latest.currency-api.pages.dev/v1/currencies",
)


# A provider could not give an exchange rate. The message is safe to show to users,
# so it never includes the API key.
class ProviderError(Exception):
    pass


# Every provider failed
class ConversionError(Exception):
    pass


# Downloads a URL and returns its JSON content
def fetch_json(url, headers=None):
    request = Request(url, headers={"User-Agent": "tool-server", **(headers or {})})
    try:
        # The timeout stops the server from waiting forever
        with urlopen(request, timeout=10) as response:
            return json.load(response)
    except HTTPError as error:        # the API answered with an error status
        raise ProviderError(f"HTTP {error.code}") from None
    except (OSError, ValueError):     # no network, timeout or invalid JSON
        raise ProviderError("no valid response") from None


# Checks that a value from an API response is a positive, finite number
def check_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ProviderError("invalid number in the response")
    if not (math.isfinite(value) and value > 0):
        raise ProviderError("invalid number in the response")
    return value


# Looks up a currency in a table of rates
def find_rate(rates, code):
    rate = rates.get(code) if isinstance(rates, dict) else None
    if rate is None:
        raise ProviderError("currency not supported")
    return check_number(rate)


# Builds the answer when the API only gives a rate.
# The result keeps 10 significant digits instead of a fixed number of decimals,
# so small amounts such as 0.0000229 BTC are not rounded away.
def from_rate(rate, amount):
    return {"rate": rate, "result": float(f"{amount * rate:.10g}")}


# 1. RapidAPI: Currency Conversion and Exchange Rates (needs RAPIDAPI_KEY)
def rapidapi(source, target, amount):
    key = os.environ.get("RAPIDAPI_KEY")
    if not key:
        raise ProviderError("RAPIDAPI_KEY is not set")
    query = urlencode({"from": source, "to": target, "amount": amount})
    data = fetch_json(
        f"https://{RAPIDAPI_HOST}/convert?{query}",
        {"x-rapidapi-host": RAPIDAPI_HOST, "x-rapidapi-key": key},
    )
    if not data.get("success"):
        raise ProviderError("request rejected")
    return {"rate": check_number(data["info"]["rate"]), "result": check_number(data["result"])}


# 2. open.er-api.com (free ExchangeRate-API): one request returns every rate
def open_er_api(source, target, amount):
    data = fetch_json(f"https://open.er-api.com/v6/latest/{source}")
    if data.get("result") != "success":
        raise ProviderError("request rejected")
    return from_rate(find_rate(data["rates"], target), amount)


# 3. Frankfurter: reference rates of the European Central Bank (about 30 currencies)
def frankfurter(source, target, amount):
    query = urlencode({"base": source, "symbols": target})
    data = fetch_json(f"https://api.frankfurter.dev/v1/latest?{query}")
    return from_rate(find_rate(data["rates"], target), amount)


# Downloads the rates of one code from fawazahmed0, trying the mirror if the CDN fails.
# Its codes are in lowercase, and the answer is {"date": ..., "<code>": {rates}}.
def fawaz_rate(source, target):
    code = source.lower()
    for base_url in FAWAZ_URLS:
        try:
            data = fetch_json(f"{base_url}/{code}.json")
        except ProviderError as error:
            failure = error          # try the mirror
        else:
            return find_rate(data[code], target.lower())
    raise failure


# 4. fawazahmed0: community project with fiat currencies and cryptocurrencies.
# Its rates update once a day.
def fawazahmed0(source, target, amount):
    return from_rate(fawaz_rate(source, target), amount)


# The currency providers, in the order they are tried
PROVIDERS = [
    ("rapidapi", rapidapi),
    ("open.er-api.com", open_er_api),
    ("frankfurter", frankfurter),
    ("fawazahmed0", fawazahmed0),
]


# --- Cryptocurrency prices ---
# These providers take a coin symbol (BTC, ETH...), a regular currency (EUR, USD...)
# and an amount of the coin. The "rate" they return is the price of one coin.

# 1. Coinbase: current spot price. The answer is {"data": {"amount": "46705.2", ...}}
def coinbase(coin, currency, amount):
    data = fetch_json(f"https://api.coinbase.com/v2/prices/{coin}-{currency}/spot")
    return from_rate(check_number(float(data["data"]["amount"])), amount)


# 2. Binance: price of the last trade. The answer is {"symbol": "BTCEUR", "price": "46677.08"}.
# Only the pairs Binance trades exist: it uses USDT instead of USD, so BTCUSD fails.
def binance(coin, currency, amount):
    query = urlencode({"symbol": coin + currency})
    data = fetch_json(f"https://api.binance.com/api/v3/ticker/price?{query}")
    return from_rate(check_number(float(data["price"])), amount)


# The cryptocurrency providers, in the order they are tried.
# fawazahmed0 goes last because its prices are up to a day old.
CRYPTO_PROVIDERS = [
    ("coinbase", coinbase),
    ("binance", binance),
    ("fawazahmed0", fawazahmed0),
]


# Tries each provider in order and returns the first answer.
# If every provider fails, raises ConversionError with the reason for each one.
def first_answer(provider_list, source, target, amount):
    failures = []
    for name, provider in provider_list:
        try:
            answer = provider(source, target, amount)
        except ProviderError as error:
            failures.append(f"{name}: {error}")
        except (KeyError, TypeError, AttributeError, ValueError):
            failures.append(f"{name}: unexpected response")
        else:
            return {"from": source, "to": target, "amount": amount, **answer, "source": name}
    raise ConversionError("no provider could answer (" + "; ".join(failures) + ")")


# --- Cache ---
# Remembers each rate for a while, so the same question does not spend another
# request. Crypto prices change much faster than exchange rates, so they are
# kept for less time.
CACHE_SECONDS = {"currency": 600, "crypto": 60}

# (kind, source, target) -> (when it was saved, rate, provider name)
cache = {}


# Answers from the cache if the rate is recent enough, otherwise asks the providers.
# The rate is saved, not the result, so a different amount can reuse it.
def cached_answer(kind, provider_list, source, target, amount):
    key = (kind, source, target)
    saved = cache.get(key)
    # time.monotonic() is a clock that never goes backwards, good for measuring time
    if saved and time.monotonic() - saved[0] < CACHE_SECONDS[kind]:
        _, rate, name = saved
        return {"from": source, "to": target, "amount": amount,
                **from_rate(rate, amount), "source": name, "cached": True}
    answer = first_answer(provider_list, source, target, amount)
    cache[key] = (time.monotonic(), answer["rate"], answer["source"])
    return {**answer, "cached": False}


# Converts an amount between two currencies.
# The currency codes must be three uppercase letters (the server checks it).
def convert(source, target, amount):
    if source == target:
        return {"from": source, "to": target, "amount": amount,
                "rate": 1, "result": amount, "source": "none needed", "cached": False}
    return cached_answer("currency", PROVIDERS, source, target, amount)


# Gives the value of an amount of a cryptocurrency in a regular currency.
# The codes must be uppercase letters or digits (the server checks it).
def crypto_price(coin, currency, amount):
    return cached_answer("crypto", CRYPTO_PROVIDERS, coin, currency, amount)
