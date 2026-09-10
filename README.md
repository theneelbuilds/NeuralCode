# NeuralCode

A minimal coding agent harness written in Python. It is a terminal-first coding assistant that runs shell commands, reads and edits files, tracks a plan, and drives any OpenAI-compatible chat API — OpenRouter, OpenAI, or a local server.

It is deliberately small: each piece of a coding agent lives in its own module, so the whole system is readable in an afternoon and easy to extend.

## Features

- Interactive terminal chat with a sandboxed `bash` tool
- Tools for running shell commands, reading and writing files, and making targeted edits
- Configurable model and any OpenAI-compatible API endpoint
- Tool permission rules and OS-level shell sandboxing on macOS (Seatbelt) and Linux (Bubblewrap)
- Skills loaded from project and user `.agents/skills` directories
- Subagents for exploring a codebase in a separate context window
- Todo tracking for multi-step tasks
- Saved chat sessions (`/sessions` to reopen, `/rewind` to jump back)
- Automatic context compaction, plus `/compact` to trigger it manually
- Git branch context and reminders when files change between turns

## Requirements

- [uv](https://docs.astral.sh/uv/) (Python 3.14+)
- An OpenAI-compatible API key (e.g. [OpenRouter](https://openrouter.ai))

## Setup

1. **Clone the repo and enter it.**

   ```sh
   cd neuralcode
   ```

2. **Create the virtual environment and install the package.**

   ```sh
   uv sync
   ```

   This reads `pyproject.toml` + `uv.lock` and installs everything into `.venv`.

3. **Configure your API credentials.**

   Create a `.envrc` file in the project root:

   ```sh
   export BASE_URL="https://openrouter.ai/api/v1"        # any OpenAI-compatible endpoint
   export API_KEY="sk-or-v1-..."
   export MODEL="z-ai/glm-5.2:free"                       # pick a model that supports tool calling
   ```

   - `BASE_URL` — the OpenAI-compatible API root (default for OpenRouter shown above).
   - `API_KEY` — your API key.
   - `MODEL` — model to use. Use a `:free` variant first to try things out.
   - Optional: `CONTEXT_WINDOW` (or legacy `CONTENT_WINDOW`) — context size in tokens; defaults to `128000`.

## Usage

Start a new session:

```sh
uv run --env-file .envrc neuralcode
```

Resume the most recent session:

```sh
uv run --env-file .envrc neuralcode --resume
```

Show the raw model responses (for debugging):

```sh
uv run --env-file .envrc neuralcode --debug
```

### Inside the chat

- Type normally to talk to the agent.
- **Ctrl-D** exits.
- **Option-Enter** inserts a newline in your message (the prompt is otherwise single-line).

| Command     | What it does                                                      |
|-------------|-------------------------------------------------------------------|
| `/compact`  | Summarise history so far and free up the context window           |
| `/rewind`   | Jump back to an earlier point in this chat                        |
| `/sessions` | List saved chats and open one                                     |

### Tips

- The mouse acts as a safety feature: read-only commands run silently, risky ones prompt you (`y`/`n`) before running.
- Give a failing task in one chat to a `--debug` session if you want to see exactly what the model sent.
- Your chat transcripts are saved under `~/.agents/sessions` — no setup needed.

## Project layout

| File               | Job                                                                 |
|--------------------|---------------------------------------------------------------------|
| `agent.py`         | The main loop: ask, call the model, run tools, repeat               |
| `llm.py`           | OpenAI client, model call with retries, system prompt               |
| `tools.py`         | The tools (`bash`, `read_file`, `write_file`, `str_replace`, ...)   |
| `permissions.py`   | Which tool calls run silently vs. prompt you                         |
| `sandbox.py`       | OS-level sandbox for `bash` — Seatbelt / Bubblewrap                  |
| `history.py`       | Keep the transcript small: cap, strip, and drop tool output         |
| `compact.py`       | Summarise old history into a handoff note                           |
| `subagent.py`      | Exploration subagents with their own context window                 |
| `session.py`       | Chat transcripts on disk (one JSONL file per chat)                  |
| `todos.py`         | The plan, re-injected into every turn                               |
| `context.py`       | Late injection: time, git branch, changed files, todos              |
| `ui.py` / `prompt.py` | Terminal rendering and the input line                            |
| `skills.py`        | Loads `*/SKILL.md` from `.agents/skills`                            |
| `config.py`        | Environment + `~/.agents/env` settings                              |
| `commands.py`      | Slash commands                                                      |