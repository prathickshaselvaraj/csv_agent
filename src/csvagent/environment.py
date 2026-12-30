"""Where model-written code runs: a local subprocess, or a locked-down Docker container."""

import os
import subprocess
import sys
import uuid


class LocalEnvironment:
    """Runs code directly on this machine. NOT a sandbox."""

    def __init__(self, workdir, timeout=30):
        self.workdir, self.timeout = str(workdir), timeout

    def command(self):
        return [sys.executable, "-"]

    def variables(self):
        # Pass only what Python needs, so API keys are not inherited.
        env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "LANG") if k in os.environ}
        return env | {"PYTHONIOENCODING": "utf-8", "MPLBACKEND": "Agg"}

    def cleanup(self):
        pass

    def execute(self, code):
        try:
            r = subprocess.run(self.command(), input=code, cwd=self.workdir, env=self.variables(),
                               capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=self.timeout)
            return r.returncode, r.stdout + r.stderr
        except subprocess.TimeoutExpired:
            self.cleanup()
            return -1, f"Timed out after {self.timeout}s."


class DockerEnvironment(LocalEnvironment):
    """No network, limited memory, and only the temporary work folder is mounted."""

    def __init__(self, workdir, timeout=30, image="csv-agent-sandbox"):
        super().__init__(workdir, timeout)
        self.image, self.name = image, ""

    def command(self):
        self.name = f"csvagent-{uuid.uuid4().hex[:12]}"
        user = ["--user", f"{os.getuid()}:{os.getgid()}"] if hasattr(os, "getuid") else []
        return ["docker", "run", "--rm", "-i", "--name", self.name, "--network", "none",
                "--memory", "512m", "--cpus", "1", "--pids-limit", "100", *user,
                "-e", "MPLBACKEND=Agg", "-e", "MPLCONFIGDIR=/tmp",
                "-v", f"{self.workdir}:/work", "-w", "/work", self.image, "python", "-"]

    def variables(self):
        return dict(os.environ)  # for the docker client only; not passed into the container

    def cleanup(self):
        # Killing the client does not stop the container, so remove it explicitly.
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)
