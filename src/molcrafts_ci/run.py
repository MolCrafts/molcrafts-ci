"""Run the checks `.github/ci.toml` lists: the same commands in the pre-push hook and CI.

Each command runs from the repository root the way a GitHub `shell: bash`
step does (`bash --noprofile --norc -eo pipefail`), so a multi-line command
stops at its first error and a pipe fails when any part of it does. `[env]` is
added to the environment.
"""

from __future__ import annotations

import os
import platform
import shutil
import signal
import subprocess
import time
from collections.abc import Sequence
from pathlib import Path

from molcrafts_ci.config import Check, Config
from molcrafts_ci.git import Git
from molcrafts_ci.log import Log, stderr
from molcrafts_ci.workspace import Workspace


def bash_executable() -> str:
    """Use Git Bash on Windows, never the unrelated Windows WSL launcher."""
    if platform.system() == "Windows":
        git = shutil.which("git")
        if git:
            for parent in Path(git).resolve().parents[:3]:
                candidate = parent / "bin" / "bash.exe"
                if candidate.is_file():
                    return str(candidate)
        raise RuntimeError("Git Bash is required: install Git for Windows and add Git to PATH")
    return shutil.which("bash") or "bash"


class Runner:
    """Runs checks of one repository."""

    def __init__(self, root: Path, config: Config, *, log: Log = stderr) -> None:
        self.root = root
        self.config = config
        self.log = log
        self.workspace = Workspace(root, config, log=log)

    def run(self, checks: Sequence[Check], *, python: str | None = None) -> int:
        """Run each check's commands in order; stop at the first that fails."""
        if not checks:
            self.log("molci: no checks to run")
            return 0
        if any(c.stage != "release" for c in checks):
            self.workspace.require()
        for check in checks:
            env = self._environment(check, python)
            self.log(f"== {check.name}")
            for command in check.run:
                self.log(f"$ {command}")
                code = subprocess.run(
                    self._argv(command), cwd=self.root, env=env, check=False
                ).returncode
                if code:
                    shown = "" if "\n" in command.strip() else f": {command}"
                    self.log(f"molci: check `{check.name}` failed (exit {code}){shown}")
                    return code
        return 0

    def run_limited(self, check: Check, output: Path, seconds: float) -> int | None:
        """Run CHECK into the file OUTPUT; its exit code, or None when time ran out."""
        end = time.monotonic() + seconds
        env = self._environment(check)
        with output.open("wb") as out:
            for command in check.run:
                out.write(f"$ {command}\n".encode())
                out.flush()
                process = subprocess.Popen(
                    self._argv(command),
                    cwd=self.root,
                    env=env,
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
                try:
                    code = process.wait(timeout=max(end - time.monotonic(), 0))
                except subprocess.TimeoutExpired:
                    self._stop(process)
                    return None
                except BaseException:  # Ctrl-C: the session of the check does not get it
                    self._stop(process)
                    raise
                if code:
                    return code
        return 0

    def _environment(self, check: Check, python: str | None = None) -> dict[str, str]:
        """The variables of CHECK. Without PYTHON it gets the first one it declares."""
        declared = {"UV_PYTHON": check.python[0]} if check.python else {}
        asked = {"UV_PYTHON": python} if python else {}
        env = declared | Git.environment() | self.config.env | asked
        # Checks run in the repository's own environment, not in the one molci
        # happens to be installed in (uvx, a hook's tool venv).
        return {name: value for name, value in env.items() if name != "VIRTUAL_ENV"}

    @staticmethod
    def _argv(command: str) -> list[str]:
        return [bash_executable(), "--noprofile", "--norc", "-eo", "pipefail", "-c", command]

    @staticmethod
    def _stop(process: subprocess.Popen[bytes]) -> None:
        """End a check and everything it started."""
        if platform.system() == "Windows":
            process.kill()
        else:
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
