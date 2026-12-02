# tool-add

A minimal example of LLM tool calling. A language model is given two tools, `add` and `multiply`, and the tools run as a small HTTP service.

## Project structure

```
.
├── Dockerfile       # Container image for the tool server
├── LICENSE          # MIT License
├── server.py        # HTTP server that adds or multiplies two numbers
└── client/
    ├── client.py         # Sends a prompt to the LLM and runs the tool calls
    ├── README.md
    └── requirements.txt  # Client dependencies
```

## How it works

1. The client sends your prompt and the tool definitions to the LLM.
2. If the model asks to use `add` or `multiply`, the client calls the matching endpoint on the tool server.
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

## Tool server

The server uses only the Python standard library. It listens on port `9000`.

### Run with Docker

```bash
docker build -t tool-add .
docker run --rm -p 127.0.0.1:9000:9000 tool-add
```

### Run without Docker

```bash
python server.py
```

> **Note:** The server has no authentication. When run without Docker, it listens on all network interfaces (`0.0.0.0`). The Docker command above makes it reachable only from your own machine. This project is meant as an example, not for production use.

### API

Both endpoints take the same JSON body with two numbers, `a` and `b`.

| Endpoint | Result |
| -------- | ------ |
| `POST /add` | `a + b` |
| `POST /multiply` | `a * b` |

```bash
curl -X POST http://localhost:9000/add -d '{"a": 2, "b": 3}'
curl -X POST http://localhost:9000/multiply -d '{"a": 6, "b": 7}'
```

Responses:

```json
{"result": 5}
{"result": 42}
```

| Status | Meaning |
| ------ | ------- |
| `200`  | The operation succeeded |
| `400`  | The body is not valid JSON, or `a` or `b` is missing or not a number |
| `404`  | The path is not `/add` or `/multiply` |

## Client

With the LLM server and the tool server running, follow [client/README.md](client/README.md) in another terminal.

## License

This project is released under the [MIT License](LICENSE). You are free to use, copy, modify, and share it.
