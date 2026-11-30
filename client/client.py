import json
import sys

import requests

LLM = "http://localhost:8080/v1/chat/completions"
TOOL = "http://localhost:9000/add"

tools = [{
    "type": "function",
    "function": {
        "name": "add",
        "description": "Adds two numbers and returns the result",
        "parameters": {
            "type": "object",
            "properties": {
                "a": {"type": "number"},
                "b": {"type": "number"},
            },
            "required": ["a", "b"],
        },
    },
}]

messages = [
    {"role": "system", "content": "For any addition of two numbers, ALWAYS use the add tool. Do not calculate it yourself."},
    {"role": "user", "content": sys.argv[1]}
]

while True:
    resp = requests.post(LLM, json={"messages": messages, "tools": tools}).json()
    msg = resp["choices"][0]["message"]
    calls = msg.get("tool_calls")

    if not calls:                      # the model already has the final answer
        print(msg["content"])
        break

    messages.append(msg)               # save what the model asked for
    for call in calls:
        name = call["function"]["name"]
        args = json.loads(call["function"]["arguments"])
        print("→ the model calls", name, args)
        if name == "add":
            result = requests.post(TOOL, json=args).text
        else:
            result = json.dumps({"error": f"unknown tool: {name}"})
        messages.append({
            "role": "tool",
            "tool_call_id": call["id"],
            "content": result,
        })