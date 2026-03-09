# ollama-cli-chat

A production-quality terminal chat client for local [Ollama](http://localhost:11434) models.

## Features

- Interactive terminal chat with token streaming
- Installed model discovery (`/api/tags`)
- Model download workflow (`/api/pull`) with progress updates
- REPL chat commands (`/help`, `/save`, `/model`, `/history`, `/load`, `/clear`, `/bye`)
- Markdown chat history persistence in `chats/`
- Resume previous chats from CLI flags
- Rich terminal formatting and helpful errors

## Requirements

- Python 3.10+
- Ollama running locally at `http://localhost:11434`

## Installation

```bash
pip install -r requirements.txt
```

## Usage

### Show help

```bash
python chat.py --help
```

### Start chat (interactive model selection)

```bash
python chat.py --chat
```

### Start chat with a specific model

```bash
python chat.py --chat --model gemma3:4b
```

### List installed models

```bash
python chat.py --list-models
```

### Download a model

```bash
python chat.py --pull llama3.2
```

### List saved chat files

```bash
python chat.py --history
```

### Resume a saved chat

```bash
python chat.py --resume research_notes.md
```

## REPL Commands

- `/help` - show command help
- `/save` - save chat with timestamp filename
- `/save --research_notes` - save chat to `chats/research_notes.md`
- `/save --update` - update the current loaded/saved chat file
- `/save --update research_notes.md` - update a specific chat file
- `/model` - show current model
- `/model llama3` - switch model for new prompts
- `/history` - list saved chats
- `/load research_notes.md` - load and continue a saved chat
- `/clear` - clear in-memory conversation
- `/bye` - exit chat

## Saved Chat Format

Chats are saved as markdown files under `chats/`.

Example:

```markdown
## User

hello

---

## Assistant

hi there

---
```

## Project Structure

```text
ollama-cli-chat/
├── chat.py
├── cli.py
├── ollama_api.py
├── model_manager.py
├── chat_history.py
├── command_parser.py
├── config.py
├── requirements.txt
├── README.md
└── chats/
```
