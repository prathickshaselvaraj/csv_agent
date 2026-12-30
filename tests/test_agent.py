"""Offline tests. A scripted fake model replaces the LLM, so no API key is needed."""

import json
import os
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from csvagent.agent import Agent, truncate
from csvagent.cli import main
from csvagent.environment import DockerEnvironment, LocalEnvironment

EXAMPLES = Path(__file__).parent.parent / "examples"
REVENUE = (
    "import csv\n"
    "rows = list(csv.DictReader(open('sales.csv')))\n"
    "print(sum(int(r['units']) * float(r['unit_price']) for r in rows if r['units']))"
)


def call(name, arguments, call_id="1"):
    raw = arguments if isinstance(arguments, str) else json.dumps(arguments)
    return {"id": call_id, "type": "function", "function": {"name": name, "arguments": raw}}


def reply(*calls):
    return {"role": "assistant", "content": "", "tool_calls": list(calls)}


RUN = reply(call("run_python", {"code": REVENUE}))
SUBMIT = reply(call("submit", {"answer": "1350.0"}))


class FakeModel:
    def __init__(self, *replies):
        self.replies, self.seen = list(replies), []

    def query(self, messages):
        self.seen.append(messages)
        return self.replies.pop(0), 100


def run(*replies, **kwargs):
    agent = Agent(FakeModel(*replies), LocalEnvironment(EXAMPLES, timeout=10), **kwargs)
    return agent.run("system", "Total revenue?"), agent


class AgentTest(unittest.TestCase):
    def test_runs_code_then_submits(self):
        result, agent = run(RUN, SUBMIT)
        self.assertEqual(result["status"], "Submitted")
        self.assertEqual(result["tokens"], 200)
        self.assertIn("1350.0", agent.messages[3]["content"])

    def test_rejects_submit_without_evidence(self):
        result, agent = run(SUBMIT, step_limit=1)
        self.assertEqual(result["status"], "StepLimit")
        self.assertIn("Rejected", agent.messages[-1]["content"])

    def test_rejects_submit_in_same_turn_as_code(self):
        both = reply(call("run_python", {"code": REVENUE}), call("submit", {"answer": "x"}, "2"))
        result, _ = run(both, step_limit=1)
        self.assertEqual(result["status"], "StepLimit")

    def test_stops_after_repeated_bad_calls(self):
        bad = reply(call("run_python", "not json"))
        result, _ = run(bad, {"role": "assistant", "content": "hi"}, bad)
        self.assertEqual(result["status"], "RepeatedFormatError")

    def test_token_limit(self):
        result, _ = run(RUN, token_limit=50)
        self.assertEqual(result["status"], "TokenLimit")

    def test_old_outputs_are_elided_but_kept_in_history(self):
        _, agent = run(RUN, RUN, SUBMIT, keep_observations=1)
        self.assertEqual(agent.model.seen[-1][3]["content"], "[older output removed]")
        self.assertIn("1350.0", agent.messages[3]["content"])

    def test_confirm_can_block_code(self):
        _, agent = run(RUN, confirm=lambda code: "no", step_limit=1)
        self.assertIn("rejected this code: no", agent.messages[-1]["content"])

    def test_secrets_are_hidden_and_timeouts_handled(self):
        os.environ["API_KEY"] = "secret"
        env = LocalEnvironment(EXAMPLES, timeout=1)
        self.assertIn("None", env.execute("import os; print(os.getenv('API_KEY'))")[1])
        self.assertEqual(env.execute("import time; time.sleep(5)")[0], -1)

    def test_docker_command_blocks_network(self):
        command = DockerEnvironment("/tmp/x").command()
        self.assertEqual(command[command.index("--network") + 1], "none")

    def test_truncate(self):
        self.assertLess(len(truncate("x" * 50000, 6000)), 6100)


class CommandLineTest(unittest.TestCase):
    def test_full_run_over_http(self):
        chart = "open('outputs/chart.png', 'wb').write(b'fake')"
        replies = [reply(call("run_python", {"code": chart})), SUBMIT]

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                body = json.dumps({"choices": [{"message": replies.pop(0)}]}).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        os.environ["no_proxy"] = os.environ["NO_PROXY"] = "127.0.0.1"
        out = Path(tempfile.mkdtemp())
        try:
            code = main(["run", "Total revenue?", str(EXAMPLES / "sales.csv"), "--model", "fake",
                         "--base-url", f"http://127.0.0.1:{server.server_port}/v1",
                         "--output", str(out)])
            self.assertEqual(code, 0)
            self.assertTrue((out / "chart.png").exists())
            self.assertEqual(main(["view", str(out / "trajectory.json")]), 0)
        finally:
            server.shutdown()
            server.server_close()
            shutil.rmtree(out)


if __name__ == "__main__":
    unittest.main()
