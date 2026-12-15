# Currency exchange providers.
# Each provider asks a different API for an exchange rate and answers in the same
# shape, so convert() can try them one after another until one works.
# It uses only the Python standard library.
#
# To add a provider: write a function like the ones below and add it to PROVIDERS.

import json
import os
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


# Checks that a value from an API response is a positive number
def check_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not value > 0:
        raise ProviderError("invalid number in the response")
    return value


# Looks up a currency in a table of rates
def find_rate(rates, code):
    rate = rates.get(code) if isinstance(rates, dict) else None
    if rate is None:
        raise ProviderError("currency not supported")
    return check_number(rate)


# Builds the answer when the API only gives a rate
def from_rate(rate, amount):
    return {"rate": rate, "result": round(amount * rate, 6)}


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


# 4. fawazahmed0: community project with fiat currencies and cryptocurrencies.
# Its codes are in lowercase, and the answer is {"date": ..., "<source>": {rates}}.
def fawazahmed0(source, target, amount):
    code = source.lower()
    for base_url in FAWAZ_URLS:
        try:
            data = fetch_json(f"{base_url}/{code}.json")
        except ProviderError as error:
            failure = error          # try the mirror
        else:
            return from_rate(find_rate(data[code], target.lower()), amount)
    raise failure


# The providers, in the order they are tried
PROVIDERS = [
    ("rapidapi", rapidapi),
    ("open.er-api.com", open_er_api),
    ("frankfurter", frankfurter),
    ("fawazahmed0", fawazahmed0),
]


# Converts an amount, trying each provider until one answers.
# The currency codes must be three uppercase letters (the server checks it).
def convert(source, target, amount):
    if source == target:
        return {"from": source, "to": target, "amount": amount,
                "rate": 1, "result": amount, "source": "none needed"}
    failures = []
    for name, provider in PROVIDERS:
        try:
            answer = provider(source, target, amount)
        except ProviderError as error:
            failures.append(f"{name}: {error}")
        except (KeyError, TypeError, AttributeError):
            failures.append(f"{name}: unexpected response")
        else:
            return {"from": source, "to": target, "amount": amount, **answer, "source": name}
    raise ConversionError("no provider could convert (" + "; ".join(failures) + ")")
