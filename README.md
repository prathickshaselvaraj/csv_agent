# CSV Analyst Agent

A from-scratch agent modeled on [mini-swe-agent](https://github.com/swe-agent/mini-swe-agent), used to answer questions about CSV files.

## Features

- Writes and runs Python, reads the output, and repeats until it can answer
- Works with multiple CSV files and saves PNG charts
- Step, token, time and format-error limits
- `--confirm` to approve each script
- `--docker` to run code without network access
- Saves every run; `csv-agent view` replays it
- Refuses an answer until some code has run successfully

## Install

Needs Python 3.11+.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[analysis]"
```

## Run

```bash
export API_KEY=your_key
export MODEL=your_model_name                 # must support tool calling
export BASE_URL=https://api.openai.com/v1    # or another OpenAI-compatible URL
csv-agent run "Which region had the highest revenue?" examples/sales.csv
csv-agent view runs/latest/trajectory.json
```

Windows PowerShell: use `$env:API_KEY="your_key"`.

Sandbox:

```bash
docker build -t csv-agent-sandbox .
csv-agent run "Plot revenue by month" examples/sales.csv --docker
```

Tests (no key needed): `python -m unittest discover -s tests -v`

## Architecture

```
cli.py ──> Agent (agent.py) ──> Model (model.py) ──> LLM API
                 │
                 └──> Environment (environment.py) ──> subprocess or Docker
```

| File | Role |
|---|---|
| `agent.py` | Loop, limits, context trimming, saving |
| `model.py` | API calls, tool definitions, retries |
| `environment.py` | Code execution |
| `exceptions.py` | `Stop` ends a run with a status |
| `config.toml` | Prompt and limits |

## Compared with mini-swe-agent

Studied at commit `eea7bc9`.

| Idea | mini-swe-agent | Here |
|---|---|---|
| Loop | `agents/default.py` | `agent.py`, same query/execute cycle |
| Model | LiteLLM and others | Plain HTTP |
| Tool | `bash` | `run_python`, `submit` |
| Finish | Echo a marker string | `submit` tool |
| Limits | Cost, time, steps | Tokens, time, steps |
| Long history | Compaction | Removes old tool outputs |
| Execution | Local, Docker and more | Local, Docker |

## Limitations

- Without `--docker`, generated code can access your files and network.
- Printed data is sent to the model provider.
- The evidence check does not prove the answer is correct.
- The time limit is checked between steps.
- Tested with a fake model only. The Docker mode has not been run.
