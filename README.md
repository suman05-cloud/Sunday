# Sunday

A terminal-only local agent powered by Ollama. It can search the web, use MySQL to retain durable non-secret memories, and read/write files beneath a configured workspace.

## Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Set `MYSQL_PASSWORD` in `.env` to your local MySQL root password. The default `OLLAMA_MODEL=qwen2.5:7b` supports native tool calling. Then initialize the database:

```powershell
python .\scripts\init_db.py
ollama pull qwen2.5:7b
```

Start an interactive session:

```powershell
python -m sunday.cli
```

Or run one prompt:

```powershell
python -m sunday.cli "Search the web for Ollama tool calling examples"
```

## Safety model

`SUNDAY_WORKSPACE` is the only filesystem area this agent can access; it defaults to this project. File writes, folder creation, and deletion ask in the terminal for approval. The agent cannot delete non-empty folders. Use `--auto-approve` only in an attended, trusted workflow.

Never put passwords or API keys in a prompt or memory. `.env` is ignored by git.
