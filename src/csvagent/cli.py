"""Command line: `csv-agent run ...` and `csv-agent view trajectory.json`."""

import argparse
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import tomllib
from pathlib import Path

from .agent import Agent
from .environment import DockerEnvironment, LocalEnvironment
from .model import Model


def ask_user(code):
    reply = input("Run this code? [Enter = yes, or type why not] ").strip()
    return "" if reply.lower() in ("", "y", "yes") else reply


def library_note(docker):
    if docker:
        return "pandas and matplotlib are installed."
    found = [n for n in ("pandas", "matplotlib") if importlib.util.find_spec(n)]
    return f"Installed extras: {', '.join(found) or 'none, use the standard library'}."


def run(args, parser):
    if not args.model:
        parser.error("set --model or the MODEL environment variable")
    for path in args.files:
        if not path.is_file():
            parser.error(f"file not found: {path}")
    if len({p.name for p in args.files}) != len(args.files):
        parser.error("input files must have different names")
    if args.docker and not shutil.which("docker"):
        parser.error("docker is not installed or not on PATH")

    config = tomllib.loads(args.config.read_text(encoding="utf-8"))
    agent_config, env_config = config["agent"], config["environment"]
    if args.steps is not None:
        agent_config["step_limit"] = args.steps

    with tempfile.TemporaryDirectory() as workdir:
        work = Path(workdir)
        (work / "outputs").mkdir()
        for path in args.files:
            shutil.copy(path, work / path.name)  # originals stay untouched
        if args.docker:
            env = DockerEnvironment(work, env_config["timeout"], env_config["docker_image"])
        else:
            env = LocalEnvironment(work, env_config["timeout"])
        agent = Agent(Model(args.model, args.base_url, os.getenv("API_KEY")), env,
                      confirm=ask_user if args.confirm else None,
                      trajectory=args.output / "trajectory.json", log=print, **agent_config)
        system = config["prompts"]["system"].format(
            files=", ".join(p.name for p in args.files), libs=library_note(args.docker))
        result = agent.run(system, args.question)
        for chart in (work / "outputs").glob("*.png"):
            if not chart.is_symlink():  # do not follow links made by generated code
                shutil.copy(chart, args.output / chart.name)
                print(f"Saved chart: {args.output / chart.name}")

    print(f"\n=== {result['status']} | {result['steps']} steps | {result['tokens']} tokens ===")
    print(result["answer"])
    return 0 if result["status"] == "Submitted" else 1


def view(args):
    data = json.loads(args.trajectory.read_text(encoding="utf-8"))
    for message in data["messages"]:
        print(f"\n[{message['role']}]\n{message.get('content', '')}")
        for call in message.get("tool_calls", []):
            print(f"-> {call['function']['name']}: {call['function']['arguments']}")
    print(f"\nResult: {data['result']}")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(prog="csv-agent")
    commands = parser.add_subparsers(dest="command", required=True)
    r = commands.add_parser("run", help="ask a question about CSV files")
    r.add_argument("question")
    r.add_argument("files", nargs="+", type=Path)
    r.add_argument("--model", default=os.getenv("MODEL"))
    r.add_argument("--base-url", default=os.getenv("BASE_URL", "https://api.openai.com/v1"))
    r.add_argument("--confirm", action="store_true", help="approve each script before it runs")
    r.add_argument("--docker", action="store_true", help="run code in a sandbox container")
    r.add_argument("--steps", type=int)
    r.add_argument("--output", type=Path, default=Path("runs/latest"))
    r.add_argument("--config", type=Path, default=Path(__file__).with_name("config.toml"))
    v = commands.add_parser("view", help="read a saved run")
    v.add_argument("trajectory", type=Path)
    args = parser.parse_args(argv)
    return run(args, parser) if args.command == "run" else view(args)


if __name__ == "__main__":
    sys.exit(main())
