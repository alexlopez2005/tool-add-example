# tool-add

A minimal example of LLM tool calling. A language model is given four tools, `add`, `multiply`, `convert` (currency conversion) and `crypto_price` (cryptocurrency prices), and the tools run as a small HTTP service.

## Project structure

```
.
├── Dockerfile       # Container image for the tool server
├── LICENSE          # MIT License
├── server.py        # HTTP server with the add, multiply, convert and crypto_price tools
├── providers.py     # The exchange rate and cryptocurrency price APIs
└── client/
    ├── client.py         # Sends a prompt to the LLM and runs the tool calls
    ├── README.md
    └── requirements.txt  # Client dependencies
```

## How it works

1. The client sends your prompt and the tool definitions to the LLM.
2. If the model asks to use a tool, the client calls the matching endpoint on the tool server.
3. The client sends the result back to the model.
4. This repeats until the model returns a final answer.

## LLM server (llama.cpp on macOS and Linux)

The client needs a language model running on port `8080`. These steps use [llama.cpp](https://github.com/ggml-org/llama.cpp) with the [NVIDIA-Nemotron-3.5-Bolt-E4B-4GB](https://huggingface.co/nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB) model.

1. Install llama.cpp with [Homebrew](https://brew.sh), which works on both macOS and Linux:

   ```bash
   brew install llama.cpp
   ```

2. Start the server:

   ```bash
   llama-server \
     -hf nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB \
     --jinja -ngl 99 -c 8192 \
     --host 127.0.0.1 --port 8080
   ```

   The command is the same on macOS and Linux. The first run downloads the model, so it can take a while. Keep this terminal open while you use the client.

> **Linux GPU note:** `-ngl` only has an effect if your llama.cpp build supports your GPU. Check the server's startup messages to see whether it is using the GPU. Without GPU support, the model runs on the CPU, which is usually slower. For other installation options, see the [llama.cpp installation guide](https://github.com/ggml-org/llama.cpp/blob/master/docs/install.md) and [build instructions](https://github.com/ggml-org/llama.cpp/blob/master/docs/build.md).

| Option | Meaning |
| ------ | ------- |
| `-hf` | Downloads the model from Hugging Face |
| `--jinja` | Uses the Jinja chat template, needed here for tool calling |
| `-ngl 99` | Runs up to 99 model layers on the GPU |
| `-c 8192` | Sets the context size to 8192 tokens |
| `--host 127.0.0.1` | Accepts connections only from your own machine |
| `--port 8080` | Sets the port that the client connects to |

The model has its own license. See its Hugging Face page.

## Currency providers

The `convert` tool asks several exchange rate APIs, one after another, until one answers. They are defined in [providers.py](providers.py), in this order:

| # | Provider | Currencies | Key | Notes |
| - | -------- | ---------- | --- | ----- |
| 1 | [Currency Conversion and Exchange Rates](https://rapidapi.com/principalapis/api/currency-conversion-and-exchange-rates) (RapidAPI) | many | yes | Your plan has a request limit |
| 2 | [open.er-api.com](https://www.exchangerate-api.com/docs/free) | about 160 | no | Free, rates update daily. Its terms ask you to credit the source |
| 3 | [Frankfurter](https://frankfurter.dev) | about 30 | no | European Central Bank reference rates |
| 4 | [fawazahmed0/currency-api](https://github.com/fawazahmed0/exchange-api) | about 340 | no | Community project, includes cryptocurrencies |

If one fails (no key, no network, limit reached, currency not supported), the next one is tried. The answer says which one was used in its `source` field. If every provider fails, the server answers with status `502` and the reason for each.

Providers 2 to 4 need no setup, so `convert` works without a key. To use RapidAPI first:

1. Subscribe to the API on RapidAPI and check the limits of your plan.
2. Create your environment file: `cp .env.example .env`
3. Paste your application key into `.env` after `RAPIDAPI_KEY=`.

Git ignores `.env`. Never commit your key. To add a provider, write a function in `providers.py` and add it to the `PROVIDERS` list.

## Cryptocurrency providers

The `crypto_price` tool gives the value of an amount of a cryptocurrency (such as `BTC` or `ETH`) in a regular currency. It works the same way, with its own list, `CRYPTO_PROVIDERS`:

| # | Provider | Key | Notes |
| - | -------- | --- | ----- |
| 1 | [Coinbase](https://docs.cdp.coinbase.com/coinbase-app/docs/api-prices) | no | Current spot price |
| 2 | [Binance](https://developers.binance.com/docs/binance-spot-api-docs/rest-api) | no | Price of the last trade. Only pairs that Binance trades, so it uses `USDT` instead of `USD` |
| 3 | [fawazahmed0/currency-api](https://github.com/fawazahmed0/exchange-api) | no | Prices update once a day |

None of them needs a key. Prices change all the time, so two answers a few seconds apart can differ.

## Cache

The server remembers each rate for a while, so asking the same thing again spends no request and answers at once:

| Tool | Kept for |
| ---- | -------- |
| `convert` | 10 minutes |
| `crypto_price` | 1 minute, because crypto prices change faster |

The rate is saved, not the result, so a different amount for the same pair also uses the cache. Answers include `"cached": true` when they come from it. Failed requests are not saved. The cache lives in memory and is emptied when the server stops. The times are in `CACHE_SECONDS` in `providers.py`.

## Tool server

The server uses only the Python standard library. It listens on port `9000`.

### Run with Docker

```bash
docker build -t tool-add .
docker run --rm --env-file .env -p 127.0.0.1:9000:9000 tool-add
```

### Run without Docker

```bash
python server.py
```

> **Note:** The server has no authentication. When run without Docker, it listens only on your own machine (`127.0.0.1`) unless you set the `HOST` variable. The Docker command above also makes it reachable only from your own machine. This project is meant as an example, not for production use.

### API

`/add` and `/multiply` take a JSON body with two numbers, `a` and `b`. `true` and `false` are not accepted as numbers. `/convert` takes `from` and `to` (3-letter currency codes) and a positive `amount`. `/crypto_price` takes the same fields, but `from` is a cryptocurrency symbol of 2 to 10 letters or digits.

| Endpoint | Result |
| -------- | ------ |
| `POST /add` | `a + b` |
| `POST /multiply` | `a * b` |
| `POST /convert` | `amount` converted from `from` to `to` |
| `POST /crypto_price` | Value of `amount` coins of `from`, in the currency `to` |

```bash
curl -X POST http://localhost:9000/add -d '{"a": 2, "b": 3}'
curl -X POST http://localhost:9000/multiply -d '{"a": 6, "b": 7}'
curl -X POST http://localhost:9000/convert -d '{"from": "EUR", "to": "USD", "amount": 100}'
curl -X POST http://localhost:9000/crypto_price -d '{"from": "BTC", "to": "EUR", "amount": 1}'
```

Responses of the first two (`/convert` and `/crypto_price` return `from`, `to`, `amount`, `rate`, `result`, `source` and `cached`):

```json
{"result": 5}
{"result": 42}
```

| Status | Meaning |
| ------ | ------- |
| `200`  | The operation succeeded |
| `400`  | The body is not valid JSON, an input value is missing or invalid, or the result is too large |
| `404`  | The path is not `/add`, `/multiply`, `/convert` or `/crypto_price` |
| `502`  | No provider could answer (no network, unknown currency or coin, limits reached...) |

Errors are JSON too, for example `{"error": "Invalid tool"}`.

## Client

With the LLM server and the tool server running, follow [client/README.md](client/README.md) in another terminal.

## License

This project is released under the [MIT License](LICENSE). You are free to use, copy, modify, and share it.
