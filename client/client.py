# A minimal example of LLM tool calling.
# The model decides when to use a tool, but this program is what actually runs it.
# 
# Usage: python client.py "What is 1234 + 5678?"

import json
import sys

import requests

# Addresses of the LLM server and the tool server
LLM = "http://localhost:8080/v1/chat/completions"
TOOL = "http://localhost:9000/add"

# Tool definitions sent to the model. The model only sees this description,
# not the code. The parameters are described with JSON Schema.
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

# The conversation history. The system message sets the rules,
# and the user message is the first command-line argument.
messages = [
    {"role": "system", "content": "For any addition of two numbers, ALWAYS use the add tool. Do not calculate it yourself."},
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
        if name == "add":
            result = requests.post(TOOL, json=args).text
        else:
            result = json.dumps({"error": f"unknown tool: {name}"})
        # Add the result to the history. tool_call_id links it to its request.
        messages.append({
            "role": "tool",
            "tool_call_id": call["id"],
            "content": result,
        })