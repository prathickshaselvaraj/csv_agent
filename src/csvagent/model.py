"""Client for any OpenAI-compatible chat API with tool calling."""

import json
import time
import urllib.error
import urllib.request


def _tool(name, description, argument):
    return {"type": "function", "function": {
        "name": name, "description": description,
        "parameters": {"type": "object", "properties": {argument: {"type": "string"}},
                       "required": [argument]}}}


TOOLS = [
    _tool("run_python", "Run a Python script and return its output.", "code"),
    _tool("submit", "Submit the final answer and stop.", "answer"),
]
ARGUMENT = {"run_python": "code", "submit": "answer"}
RETRY_CODES = (429, 500, 502, 503, 504)


class Model:
    def __init__(self, name, base_url, api_key=None, attempts=4):
        self.name, self.key, self.attempts = name, api_key, attempts
        self.url = base_url.rstrip("/") + "/chat/completions"

    def query(self, messages):
        """Return (assistant_message, total_tokens_used_by_this_call)."""
        body = json.dumps({"model": self.name, "messages": messages, "tools": TOOLS}).encode()
        headers = {"Content-Type": "application/json", "User-Agent": "csv-agent"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        for attempt in range(1, self.attempts + 1):
            try:
                request = urllib.request.Request(self.url, body, headers)
                with urllib.request.urlopen(request, timeout=120) as response:
                    data = json.load(response)
                tokens = (data.get("usage") or {}).get("total_tokens", 0)
                return data["choices"][0]["message"], tokens
            except urllib.error.HTTPError as e:
                if e.code not in RETRY_CODES or attempt == self.attempts:
                    detail = e.read().decode(errors="replace")[:500]
                    raise RuntimeError(f"API error {e.code}: {detail}") from e
            except (urllib.error.URLError, TimeoutError) as e:
                if attempt == self.attempts:
                    raise RuntimeError(f"Cannot reach the API: {e}") from e
            time.sleep(2 ** attempt)
