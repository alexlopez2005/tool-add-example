# A minimal example of LLM tool calling.
# The model decides when to use a tool, but this program is what actually runs it.
# 
# Usage: python client.py "What is 1234 + 5678?"
#        python client.py "What is 12 times 34?"
#        python client.py "How many US dollars are 100 euros?"
#        python client.py "What is the price of one bitcoin in euros?"

import json
import sys

import requests

# Addresses of the LLM server and the tool server
LLM = "http://localhost:8080/v1/chat/completions"
TOOL_SERVER = "http://localhost:9000"

# Both tools take the same two numbers, so they share one parameter schema.
# The parameters are described with JSON Schema.
number_params = {
    "type": "object",
    "properties": {
        "a": {"type": "number"},
        "b": {"type": "number"},
    },
    "required": ["a", "b"],
}

# Tool definitions sent to the model. The model only sees these descriptions,
# not the code. The tool name is also the endpoint path on the tool server.
tools = [
    {
        "type": "function",
        "function": {
            "name": "add",
            "description": "Adds two numbers and returns the result",
            "parameters": number_params,
        },
    },
    {
        "type": "function",
        "function": {
            "name": "multiply",
            "description": "Multiplies two numbers and returns the result",
            "parameters": number_params,
        },
    },
    {
        "type": "function",
        "function": {
            "name": "convert",
            "description": "Converts an amount of money from one currency to another using current exchange rates",
            "parameters": {
                "type": "object",
                "properties": {
                    "from": {"type": "string", "description": "Source currency, 3-letter ISO 4217 code such as EUR"},
                    "to": {"type": "string", "description": "Target currency, 3-letter ISO 4217 code such as USD"},
                    "amount": {"type": "number", "description": "Amount to convert"},
                },
                "required": ["from", "to", "amount"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "crypto_price",
            "description": "Gets the current value of an amount of a cryptocurrency in a regular currency. Use amount 1 for the price of one coin",
            "parameters": {
                "type": "object",
                "properties": {
                    "from": {"type": "string", "description": "Cryptocurrency symbol such as BTC or ETH"},
                    "to": {"type": "string", "description": "Regular currency, 3-letter ISO 4217 code such as EUR"},
                    "amount": {"type": "number", "description": "Amount of the cryptocurrency"},
                },
                "required": ["from", "to", "amount"],
            },
        },
    },
]

# Names of the tools the tool server can run
KNOWN_TOOLS = {"add", "multiply", "convert", "crypto_price"}

# The conversation history. The system message sets the rules,
# and the user message is the first command-line argument.
messages = [
    {"role": "system", "content": "For any addition of two numbers, ALWAYS use the add tool. For any multiplication of two numbers, ALWAYS use the multiply tool. For any currency conversion, ALWAYS use the convert tool and never guess exchange rates. For any cryptocurrency price or value, ALWAYS use the crypto_price tool and never guess prices. If a tool returns an error, say so. Do not calculate it yourself."},
    {"role": "user", "content": sys.argv[1]}
]

# Keep talking to the model until it stops asking for tools
while True:
    # Send the whole history every time, along with the available tools,
    # because each request is independent
    resp = requests.post(LLM, json={"messages": messages, "tools": tools}).json()
    msg = resp["choices"][0]["message"]
    calls = msg.get("tool_calls")

    if not calls:                      # the model already has the final answer
        print(msg["content"])
        break

    messages.append(msg)               # save what the model asked for
    # The model can request several tool calls at once
    for call in calls:
        name = call["function"]["name"]
        # The arguments arrive as a JSON string, so convert them to a dictionary
        args = json.loads(call["function"]["arguments"])
        print("→ the model calls", name, args)
        # Run the requested tool. If it doesn't exist, tell the model.
        if name in KNOWN_TOOLS:
            result = requests.post(f"{TOOL_SERVER}/{name}", json=args).text
        else:
            result = json.dumps({"error": f"unknown tool: {name}"})
        # Add the result to the history. tool_call_id links it to its request.
        messages.append({
            "role": "tool",
            "tool_call_id": call["id"],
            "content": result,
        })