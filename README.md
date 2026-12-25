# My AI Assistance

A local AI agent built from scratch in Python. It connects to a local model running on Ollama using the OpenAI-compatible API, so you don't need any paid API keys or heavy frameworks.

It keeps track of your conversation, saves chats to disk so you can pick them up later, streams replies token by token, and runs tools in a loop. It also has a basic RAG setup that searches local `.txt` files and cites where the answer came from.

There are also three standalone MCP servers built with FastMCP in the repo that expose the same tools. They aren't wired into the main agent yet.

## What it does

* **Conversation memory:** Sends the full chat history on every turn since the model itself doesn't remember past messages.
* **Saved chats:** Saves every conversation as a JSON file in `chat_history/` after each completed turn. On startup, it asks if you want to continue your last chat or start fresh.
* **Chat commands:** Use `/new` to start a fresh chat, `/chats` to list old ones, and `/resume` to load a specific chat. These are handled in Python and never sent to the model.
* **Safe writes:** Writes chat data to a temporary file first and swaps it with `os.replace` so a crash won't corrupt your history.
* **Dynamic system prompt:** Built from code on startup instead of being saved in the chat files, so any changes to the prompt apply to old chats too.
* **Tool calling & chaining:** Tools are defined with JSON schema and run locally in Python. The agent can chain multiple tool calls in a loop (capped at `MAX_STEPS = 5` so it doesn't run forever). If a tool fails, the error goes back to the model as text instead of crashing the script.
* **Streaming:** Prints responses as they generate (`stream=True`). You can hit `Ctrl+C` mid-reply to stop it while keeping the partial answer in history. Tool calls arriving in chunks during streaming are stitched back together before running.
* **Debug trace:** Set `DEBUG=True` in `.env` to see grey step-by-step logs of what the agent is doing.
* **RAG with citations:** The model decides when to call `search_knowledge_base`. Python splits `.txt` files by blank lines, embeds them once into `vector_store.json`, and returns the top 3 matching chunks with source citations like `(leave_policy.txt #3)`.
* **Standalone MCP servers:** Three FastMCP servers in `mcp_servers/` for time/city, weather, and knowledge base search.

## How it works

The model never runs code directly. When it needs outside info, it asks for a tool with arguments. Python runs that tool, adds the result to the message list, and sends it back to the model until it replies with plain text.

Right now, the agent runs its tools directly from `tools.py`. The MCP servers in `mcp_servers/` are separate programs and haven't been connected to the main loop yet.

## Persistent chat memory

`memory.py` saves each conversation as its own JSON file inside `chat_history/`. Only completed turns are saved (a tool call is never written without its result), and the chat title is just the first 40 characters of your first message.

Commands available while chatting (case-insensitive):
* `/new` - start a new chat without deleting the current one
* `/chats` - list saved chats sorted by last updated
* `/resume` - pick a saved chat by number to continue

Memory is per-chat only; the agent doesn't carry facts over from one chat file to another.

## How RAG works

Three pieces handle RAG:
1. `nomic-embed-text` turns document chunks and your questions into vectors.
2. `rag.py` compares vectors using cosine similarity and grabs the top 3 chunks.
3. `qwen3:4b` reads those chunks and writes the answer.

On the first run, the agent indexes all `.txt` files in `knowledge_base/` and saves the vectors to `knowledge_base/vector_store.json`. After that, it loads straight from the JSON file.

The repo comes with sample docs for a fictional company (Zorvex Technologies) covering leave policy, medical policy, HR, hiring, tech docs, an RCA report (`INC-4021`), and travel expenses.

To add your own docs:
1. Drop a `.txt` file into `knowledge_base/`.
2. Put a heading on the first line of each section and separate sections with a blank line.
3. Delete `knowledge_base/vector_store.json` and run the agent again to rebuild it.

## Standalone MCP servers

The `mcp_servers/` folder has three FastMCP servers exposing the same tools as `tools.py`:

* `mcp_servers/utilityServer.py` - `get_current_time`, `get_user_city`
* `mcp_servers/weatherServer.py` - `get_city_weather(city)` (uses `wttr.in`)
* `mcp_servers/knowledgeBase/knowledgeBaseServer.py` - `search_knowledge_base(query)` (has its own copy of `rag.py`, needs Ollama running and `vector_store.json`, returns top 2 chunks)

Install FastMCP (`pip install fastmcp`) if you want to run these. Because MCP servers over `stdio` use `stdout` strictly for JSON-RPC messages, these servers use Python's `logging` module (which writes to `stderr`) instead of `print()`.

## Available tools

* `get_current_time` - returns current local date and time
* `get_city_weather(city)` - fetches a one-line weather report from `wttr.in`
* `get_user_city` - returns a hard-coded demo city (Bangalore)
* `search_knowledge_base(query)` - searches local docs and returns the top 3 chunks with source labels

## Quick start

Make sure you have Python 3.10+ and [Ollama](https://ollama.com/) installed and running.

Pull the models:
```bash
ollama pull qwen3:4b
ollama pull nomic-embed-text
```

Clone the repo and set up a virtual environment:
```bash
git clone https://github.com/Khushank-singh/My_Ai_Assistance.git
cd My_Ai_Assistance
python -m venv .venv
```

Activate the environment:
* Windows: `.venv\Scripts\activate`
* Mac/Linux: `source .venv/bin/activate`

Install dependencies, copy the env file, and run from the project root:
```bash
pip install -r requirements.txt
cp .env.example .env
python simple_ai_assistant.py
```
*(On Windows, use `copy .env.example .env` instead of `cp`.)*

Type `exit`, `quit`, `bye`, or `goodbye` to close the agent.

## Configuration

Edit `.env` using `KEY=value` format (no spaces around `=`, no quotes) and restart the script after changes:

| Variable | Description |
| :--- | :--- |
| `BASE_URL` | Ollama OpenAI-compatible URL (`[http://127.0.0.1:11434/v1](http://127.0.0.1:11434/v1)`) |
| `API_KEY` | Any dummy string (required by the client, ignored by Ollama) |
| `MODEL` | Exact model name from `ollama list` (must support tool calling) |
| `DEBUG` | Set to `True` to show grey debug logs |
| `EMBED_MODEL` | Embedding model name (e.g. `nomic-embed-text`) |
| `KB_FOLDER` | Folder with `.txt` docs (default: `knowledge_base`) |
| `VECTOR_STORE_FILE` | Path for saved embeddings (default: `knowledge_base/vector_store.json`) |
| `CHAT_FOLDER` | Folder for saved chat JSON files (e.g. `chat_history`) |

## Adding your own tool

You only need to touch `tools.py`:
1. Write the Python function.
2. Add its schema (`name`, `description`, `parameters`, `required`) to `TOOLS`.
3. Map the function name in `FUNCTION_NAME_TO_FUNCTION_MAP`.

Also check the system prompt in `simple_ai_assistant.py` so the model knows it is allowed to use the new tool.

## Project structure

```text
My_Ai_Assistance/
├── simple_ai_assistant.py    # Chat loop, streaming, agent loop, and chat commands
├── tools.py                  # Tool functions, JSON schemas, and run_tool()
├── rag.py                    # Chunking, embeddings, vector store, and search()
├── memory.py                 # save_chat(), load_chat(), and list_chats()
├── mcp_servers/              # Standalone FastMCP servers
│   ├── utilityServer.py
│   ├── weatherServer.py
│   └── knowledgeBase/
│       ├── knowledgeBaseServer.py
│       └── rag.py            # Self-contained RAG copy for the MCP server
├── knowledge_base/
│   ├── *.txt                 # Sample company documents
│   └── vector_store.json     # Generated on first run (git-ignored)
├── chat_history/             # Saved JSON chat logs (git-ignored)
├── Utilities/
│   └── utilities.py          # Debug logging helper
├── .env.example              # Environment variable template
├── requirements.txt          # Python dependencies
└── LICENSE                   # MIT License
```

## Limitations

* Chat history isn't trimmed, so very long resumed chats can hit the model's context limit.
* Saved chats are plain-text JSON on disk (unencrypted).
* Editing docs or changing `EMBED_MODEL` won't auto-rebuild `vector_store.json`; delete it manually to re-index.
* Running two instances at the same time can overwrite the same chat file.
* Search is brute-force cosine similarity with no minimum score threshold, so it always returns the top 3 chunks even if none are relevant.
* Smaller local models can occasionally call the wrong tool, drop arguments, or ignore system prompt rules.
* `mcp_servers/knowledgeBase/rag.py` is a separate copy of `rag.py`, so changes to one don't sync to the other.
* The main agent isn't an MCP client yet.

## Author

Khushank Singh - [GitHub](https://github.com/Khushank-singh)

## License

MIT License. See `LICENSE` for details.