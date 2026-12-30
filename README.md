# CSV Analyst Agent

A from-scratch agent modeled on [mini-swe-agent](https://github.com/swe-agent/mini-swe-agent). You ask a question about one or more CSV files. The agent writes Python, runs it, reads the output, and answers.

This is a learning project. It is not a production tool, and it is not a security sandbox by default.

## How it works

1. The question and message history are sent to the model.
2. The model calls `run_python` with a script.
3. The script runs in a subprocess (or a Docker container with `--docker`).
4. The output is added to the history.
5. This repeats until the model calls `submit`, or a limit is reached.

`submit` is rejected if no code has run successfully, or if it is called in the same turn as code.

## Features

- Writes and runs Python, reads the output, and repeats until it can answer
- Works with one or more CSV files
- Saves PNG charts to the run folder
- Limits on steps, tokens, time, and repeated format errors
- `--confirm` to approve each script before it runs (typing "n" rejects that script, but the run continues until Ctrl+C)
- `--docker` to run code with no network access (not yet tested)
- Saves every run to `trajectory.json`; `csv-agent view` replays it
- Removes old tool outputs from the context to keep requests small

## Requirements

- Python 3.11+
- An API key from an OpenAI-compatible provider whose model supports tool calling
- Tested with Google Gemini (`gemini-2.5-flash`) through Google's OpenAI-compatible endpoint

## Install

```bash
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -e ".[analysis]"
```

`[analysis]` installs pandas and matplotlib. Without it, the agent uses only the standard library.

## Configure

Set three environment variables.

| Variable | Value |
|---|---|
| `API_KEY` | your provider key |
| `MODEL` | `gemini-2.5-flash` |
| `BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai/` |

Linux or macOS:

```bash
export API_KEY=your_key
export MODEL=gemini-2.5-flash
export BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
```

Windows PowerShell:

```powershell
$env:API_KEY="your_key"
$env:MODEL="gemini-2.5-flash"
$env:BASE_URL="https://generativelanguage.googleapis.com/v1beta/openai/"
```

These values last only for the current terminal session. Never commit your key.

## Run

```bash
csv-agent run "Which region had the highest revenue?" examples/sales.csv
csv-agent view runs/latest/trajectory.json
```

Windows: use backslashes, such as `examples\sales.csv`.

If `csv-agent` is not recognized, use `python -m csvagent.cli run ...` instead.

Results go to `runs/latest/`: `trajectory.json` and any PNG charts.

### Options

| Option | Purpose |
|---|---|
| `--model` | Model name (overrides `MODEL`) |
| `--base-url` | API URL (overrides `BASE_URL`) |
| `--confirm` | Ask before each script runs |
| `--docker` | Run scripts in the sandbox container |
| `--steps N` | Maximum number of steps |
| `--output DIR` | Where to save results |
| `--config FILE` | Use a different `config.toml` |

### Docker sandbox (optional, untested)

```bash
docker build -t csv-agent-sandbox .
csv-agent run "Plot revenue by month" examples/sales.csv --docker
```

The intended design: no network access, 512 MB of memory, and only the temporary work folder mounted.

## Real-data helpers

The `fetch_*.py` scripts are not part of the agent package. They create CSV files for testing.

| Script | Source | Output | Notes |
|---|---|---|---|
| `fetch_live.py` | Open-Meteo, current conditions | `live_weather.csv` | One row per run (appends) |
| `fetch_dataset.py` | Open-Meteo, hourly data | `live_dataset.csv` | 4 cities, 384 rows, overwritten each run, UTC |
| `fetch_flights.py` | OpenSky Network, live aircraft | `live_flights.csv` | About 10,000 aircraft per snapshot (appends); anonymous use is rate-limited |

Example:

```bash
python fetch_flights.py
csv-agent run "How many aircraft were recorded in each fetched_at snapshot?" live_flights.csv
```

Weather data comes from a forecast model, so it is an estimate. Flight data comes from receivers, so coverage is uneven: dense over the US and Europe, sparse over oceans.

## Tests

Tests run offline with a scripted fake model. No API key is needed.

```bash
python -m unittest discover -s tests -v
```

Expected: 11 tests, `OK`. The printed conversation in the output comes from the full-CLI test and is expected.

## Project structure

```
csv-agent/
├── examples/sales.csv            sample data
├── src/csvagent/
│   ├── agent.py                  loop, limits, context trimming, saving
│   ├── cli.py                    commands: run, view
│   ├── config.toml               prompt and limits
│   ├── environment.py            code execution (local or Docker)
│   ├── exceptions.py             Stop: ends a run with a status
│   ├── model.py                  API calls, tool definitions, retries
│   └── __init__.py
├── tests/test_agent.py           offline tests
├── .github/workflows/test.yml    test workflow (not yet run on GitHub)
├── fetch_live.py                 real-data helper (weather, current)
├── fetch_dataset.py              real-data helper (weather, 4 cities)
├── fetch_flights.py              real-data helper (aircraft)
├── Dockerfile                    sandbox image (untested)
├── pyproject.toml
├── WORK_LOG.md                   testing record
└── README.md
```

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

I studied the mini-swe-agent repository on GitHub and built a smaller version.

| Idea | mini-swe-agent | This project |
|---|---|---|
| Loop | `agents/default.py` | `agent.py`, same query and execute cycle |
| Model | LiteLLM and others | Plain HTTP to an OpenAI-compatible API |
| Tool | `bash` | `run_python`, `submit` |
| Finish | Echo a marker string | `submit` tool |
| Limits | Cost, time, steps | Tokens, time, steps, format errors |
| Long history | Compaction | Removes old tool outputs from the request |
| Execution | Local, Docker, and more | Local, Docker |

## Testing status

| Check | Status |
|---|---|
| 11 offline unit tests | Passed (Windows, PowerShell, venv) |
| Sales question, real model | Passed; answer verified by hand |
| Weather data, real model | Passed after a time-zone fix |
| Flight data, real model | Passed; counts match a second method |
| Trajectory save and `view` | Works |
| No-data question (June) | Passed |
| Chart (PNG) from a real run | Passed |
| `--confirm` | Rejects code and asks again; does not stop on "n". Stop with Ctrl+C. |
| `--docker` | Not tested (Docker not running) |
| GitHub Actions workflow | Passed on GitHub Actions (commit `6c8b80f`) |

## Limitations

- Without `--docker`, generated code can read your files and access the network.
- Data the agent prints is sent to the model provider. Whole files are not uploaded.
- The evidence check only confirms that some code ran. It does not prove the answer is correct.
- Cross-checks in the agent's answers often repeat the same logic, so they confirm arithmetic, not method.
- The time limit is checked between steps, not during a step.
- Written answers can contain errors, such as wrong row counts or wrong units. Verify important numbers yourself.
- Runs cost tokens. A simple question on a small file used about 4,000 to 15,000 tokens.