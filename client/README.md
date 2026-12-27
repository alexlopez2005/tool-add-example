# Client

A command-line client that connects an LLM to the `add`, `multiply`, `convert` and `crypto_price` tools. It sends your prompt to the model, runs any tool calls the model requests, and prints the final answer.

## Requirements

- Python 3
- The [`requests`](https://pypi.org/project/requests/) library
- The tool server running on `http://localhost:9000` (see the [main README](../README.md))
- An LLM server running on `http://localhost:8080`, with an OpenAI-compatible `/v1/chat/completions` endpoint and tool calling support (see [LLM server setup](../README.md#llm-server-llamacpp-on-macos-and-linux))

## Installation

From the `client` directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Usage

Pass your prompt as a single quoted argument:

```bash
python client.py "What is 1234 + 5678?"
python client.py "What is 123 times 456?"
python client.py "What is (12 times 34) plus 100?"
python client.py "How many US dollars are 100 euros?"
python client.py "What is the price of one bitcoin in euros?"
```

When the model calls a tool, the client prints the tool name and arguments, followed later by the model's final answer. A question like the third one makes the model call `multiply` first and then `add` with that result.

The system prompt tells the model to always use the tools to add, multiply, convert currencies or get cryptocurrency prices, and not to calculate or guess the result itself. See the [currency providers](../README.md#currency-providers) and [cryptocurrency providers](../README.md#cryptocurrency-providers).

## Configuration

The server addresses are constants at the top of `client.py`:

| Constant | Default value |
| -------- | ------------- |
| `LLM`    | `http://localhost:8080/v1/chat/completions` |
| `TOOL_SERVER` | `http://localhost:9000` |

The client calls `TOOL_SERVER/<tool name>`, so `add` goes to `/add` and `multiply` goes to `/multiply`.
