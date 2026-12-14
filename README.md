# QWEN LITE

A small local AI agent that runs fully on your own machine with Ollama.
No cloud, no API keys, no telemetry. Ask it in plain language; it picks the
right tool, runs it and answers. Works offline too.

```
$ qwen "how many cores does this machine have?"
$ qwen "scan my wifi networks and count them"
$ qwen "read the report.pdf and summarize it"
$ qwen "check why my internet feels slow"
```

## What it can do

| Area | Tools |
|---|---|
| Shell | run any command (bash / PowerShell), run a Python snippet |
| Files | read (txt/code/PDF/docx/ipynb), write, edit, list, search, find |
| Web | DuckDuckGo search, fetch a URL as text |
| Network | wifi scan, LAN device scan, TCP port scan (your own network), connection doctor with safe repair |
| Memory | long-term notes (remember/recall), local knowledge-base search, session resume |
| Desktop | clipboard, notifications, plan file, background jobs |

Everything is a plain tool the model calls through Ollama's tool-calling API.
No hidden steps, no auto-elevation, no data leaves the machine.

## Install

Requires [Ollama](https://ollama.com/download) (~5 GB model download on first run).

**macOS / Linux**

```bash
./install.sh
```

**Windows** (PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File install.ps1
```

Installs the `qwen3:8b` base model, builds the `qwen-lite` agent model from the
Modelfile, and puts a `qwen` launcher on your PATH.

## Usage

```bash
qwen                          # interactive chat (type "exit" to quit)
qwen "one-shot question"      # single question, then done
qwen devam                    # resume the last session
```

Inside chat: `/derin` toggles deep thinking, `/hizli` back to fast mode.

## Notes

- Runs your commands locally on your user account. It does not install
  services, does not touch the registry or autoruns, does not phone home.
- The network tools (wifi scan, LAN scan, port scan, connection doctor) are
  meant for **auditing networks and machines you own or are authorized to
  test**. Use them on your own devices and lab only.
- Memory and sessions live in `~/.qwenlite/`.
