"""The agent loop: query the model, execute its tool calls, repeat."""

import json
import time
from pathlib import Path

from .exceptions import Stop
from .model import ARGUMENT


def truncate(text, limit):
    if len(text) <= limit:
        return text
    half = limit // 2
    return f"{text[:half]}\n... [{len(text) - limit} characters cut] ...\n{text[-half:]}"


class Agent:
    def __init__(self, model, env, *, step_limit=15, token_limit=0, time_limit_seconds=0,
                 max_format_errors=3, keep_observations=6, output_limit=6000,
                 confirm=None, trajectory=None, log=lambda text: None):
        self.model, self.env = model, env
        self.step_limit, self.token_limit = step_limit, token_limit
        self.time_limit, self.max_format_errors = time_limit_seconds, max_format_errors
        self.keep_observations, self.output_limit = keep_observations, output_limit
        self.confirm = confirm  # function(code) -> "" to run, or a reason to reject
        self.trajectory, self.log = trajectory, log
        self.messages, self.steps, self.tokens = [], 0, 0

    def run(self, system, question):
        """Return {status, answer, steps, tokens}. Always saves the trajectory."""
        self.messages = [{"role": "system", "content": system},
                         {"role": "user", "content": question}]
        self.steps = self.tokens = self.format_errors = 0
        self.has_evidence, self.started = False, time.time()
        status, answer = "Error", ""
        try:
            while True:
                self.step()
                self.save()
        except Stop as stop:
            status, answer = stop.status, stop.answer
        except KeyboardInterrupt:
            status = "Interrupted"
        finally:
            result = {"status": status, "answer": answer,
                      "steps": self.steps, "tokens": self.tokens}
            self.save(result)
        return result

    def check_limits(self):
        if self.step_limit and self.steps >= self.step_limit:
            raise Stop("StepLimit")
        if self.token_limit and self.tokens >= self.token_limit:
            raise Stop("TokenLimit")
        if self.time_limit and time.time() - self.started >= self.time_limit:
            raise Stop("TimeLimit")

    def context(self):
        """Elide old tool outputs in what is sent; the saved history stays complete."""
        outputs = [i for i, m in enumerate(self.messages) if m["role"] == "tool"]
        old = set(outputs[:-self.keep_observations]) if self.keep_observations else set()
        return [m | {"content": "[older output removed]"} if i in old else m
                for i, m in enumerate(self.messages)]

    def step(self):
        self.check_limits()
        reply, tokens = self.model.query(self.context())
        self.steps += 1
        self.tokens += tokens
        calls = reply.get("tool_calls") or []
        message = {"role": "assistant", "content": reply.get("content") or ""}
        if calls:
            message["tool_calls"] = calls
        self.messages.append(message)
        self.log(f"\n--- step {self.steps} ---\n{message['content']}")

        if not calls:
            self.messages.append({"role": "user",
                                  "content": "No tool call found. Call run_python or submit."})
            self.count_format_error()
        answer = None
        for call in calls:  # every tool call needs a matching reply
            result, submitted = self.execute(call, alone=len(calls) == 1)
            answer = submitted if submitted is not None else answer
            self.log(result)
            self.messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
        if answer is not None:
            raise Stop("Submitted", answer)
        if self.format_errors and self.max_format_errors <= self.format_errors:
            raise Stop("RepeatedFormatError")

    def count_format_error(self):
        self.format_errors += 1
        if self.max_format_errors and self.format_errors >= self.max_format_errors:
            raise Stop("RepeatedFormatError")

    def execute(self, call, alone):
        """Return (tool_output, answer_or_None)."""
        name = call["function"]["name"]
        try:
            value = json.loads(call["function"]["arguments"])[ARGUMENT[name]]
            if not isinstance(value, str):
                raise ValueError("argument must be a string")
        except (KeyError, ValueError, TypeError) as e:
            self.format_errors += 1  # limit is checked after all calls get a reply
            return f"Invalid tool call ({type(e).__name__}: {e}).", None
        self.format_errors = 0

        if name == "submit":
            if not self.has_evidence:
                return "Rejected: run code successfully before submitting.", None
            if not alone:
                return "Rejected: read the outputs first, then call submit on its own.", None
            return "Submitted.", value

        self.log(value)
        if self.confirm and (reason := self.confirm(value)):
            return f"The user rejected this code: {reason}", None
        code, output = self.env.execute(value)
        self.has_evidence = self.has_evidence or code == 0
        return f"returncode: {code}\n{truncate(output, self.output_limit)}", None

    def save(self, result=None):
        if self.trajectory:
            path = Path(self.trajectory)
            path.parent.mkdir(parents=True, exist_ok=True)
            data = {"result": result, "messages": self.messages}
            path.write_text(json.dumps(data, indent=2), encoding="utf-8")
