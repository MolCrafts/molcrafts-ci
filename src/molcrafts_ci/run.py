"""Run the checks `.github/ci.toml` lists: the same commands in the pre-push hook and CI.

Each command runs from the repository root the way a GitHub `shell: bash`
step does (`bash --noprofile --norc -eo pipefail`), so a multi-line command
stops at its first error and a pipe fails when any part of it does. `[env]` is
added to the environment.

The hook (`molci push`) is quick rather than complete: master tests everything.
It runs the push checks whose `paths` changed and gives them BUDGET seconds in
all. A check that fails stops the push. One that runs out of time, or lacks a
tool on this machine, does not; it is named and left to master.
"""

from __future__ import annotations

import json
import os
import platform
import shutil
import signal
import subprocess
import time
from collections.abc import Callable, Iterable
from fnmatch import fnmatchcase
from pathlib import Path

from molcrafts_ci import workspace
from molcrafts_ci.config import CONFIG_PATH, Check, Config

BUDGET = 300  # seconds for all checks of one push
NOT_FOUND = 127  # what a shell returns for a command that does not exist
TAIL = 40  # lines of a failed check to print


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


def select(config: Config, names: Iterable[str]) -> list[Check]:
    """The named checks, or every one but the release checks, in file order."""
    names = list(names)
    if names:
        return [config.check(name) for name in names]
    return [c for c in config.checks if c.stage != "release"]


def _environment(config: Config) -> dict[str, str]:
    env = workspace.clean_git_env() | config.env
    # Checks run in the repository's own environment, not in the one molci
    # happens to be installed in (uvx, a hook's tool venv).
    env.pop("VIRTUAL_ENV", None)
    return env


def _argv(command: str) -> list[str]:
    return [bash_executable(), "--noprofile", "--norc", "-eo", "pipefail", "-c", command]


def run_checks(
    root: Path,
    config: Config,
    checks: list[Check],
    *,
    python: str | None = None,
    log: Callable[[str], None] = workspace.stderr,
) -> int:
    """Run each check's commands in order; stop at the first that fails."""
    if not checks:
        log("molci: no checks to run")
        return 0
    if config.partners and any(c.stage != "release" for c in checks):
        workspace.require(root, config, log=log)
    env = _environment(config)
    if python:
        env["UV_PYTHON"] = python
    for check in checks:
        log(f"== {check.name}")
        for command in check.run:
            log(f"$ {command}")
            code = subprocess.run(_argv(command), cwd=root, env=env, check=False).returncode
            if code:
                shown = "" if "\n" in command.strip() else f": {command}"
                log(f"molci: check `{check.name}` failed (exit {code}){shown}")
                return code
    return 0


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", *args],
        cwd=root,
        env=workspace.clean_git_env(),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return done.stdout.strip() if done.returncode == 0 else ""


def changed(root: Path) -> list[str] | None:
    """The files this push changes; None when that is unknown (then all did)."""
    old = os.environ.get("PRE_COMMIT_FROM_REF") or _git(root, "merge-base", "HEAD", "origin/dev")
    new = os.environ.get("PRE_COMMIT_TO_REF") or "HEAD"
    if not old or not _git(root, "rev-parse", "--verify", "--quiet", f"{old}^{{commit}}"):
        return None
    return _git(root, "diff", "--name-only", old, new).splitlines()


def affected(check: Check, files: list[str] | None) -> bool:
    if files is None or not check.paths or CONFIG_PATH.as_posix() in files:
        return True
    return any(fnmatchcase(f, pattern) for f in files for pattern in check.paths)


def push(
    root: Path,
    config: Config,
    *,
    budget: float = BUDGET,
    log: Callable[[str], None] = workspace.stderr,
) -> int:
    """The pre-push hook: the push checks this change affects, within BUDGET seconds."""
    pushed = os.environ.get("PRE_COMMIT_TO_REF", "HEAD")
    if _git(root, "rev-parse", f"{pushed}^{{commit}}") != _git(root, "rev-parse", "HEAD"):
        log("molci: the pushed commit is not checked out, so nothing is tested; master tests it")
        return 0
    files = changed(root)
    checks = [c for c in config.checks if c.stage == "push" and affected(c, files)]
    if checks:
        workspace.fetch(root, config, log=log)
    logs = Path(_git(root, "rev-parse", "--absolute-git-dir")) / "molci"
    logs.mkdir(exist_ok=True)
    env = _environment(config)
    end = time.monotonic() + budget
    for i, check in enumerate(checks):
        start = time.monotonic()
        output = logs / f"{check.name}.log"
        python = {"UV_PYTHON": check.python[0]} if check.python else {}
        code = _limited(root, python | env, check, output, end - start)
        if code is None:
            names = ", ".join(c.name for c in checks[i:])
            log(f"molci: stopped after {budget:.0f} s: {names}; master tests it")
            break
        if code == NOT_FOUND:
            lines = output.read_text("utf-8", "replace").strip().splitlines()
            log(f"molci: skipped {check.name}, a tool is missing; master tests it: {lines[-1]}")
        elif code:
            lines = output.read_text("utf-8", "replace").splitlines()
            log("\n".join(lines[-TAIL:]))
            log(f"molci: {check.name} failed (exit {code}); all output: {output}")
            log(f"molci: repeat it with `molci check {check.name}`")
            return 1
        else:
            log(f"molci: {check.name} passed in {time.monotonic() - start:.0f} s")
    if not checks:
        log("molci: no check is affected by this push")
    if red := red_master(root):
        log(f"molci: master is red, fix that first: {red}")
    return 0


def _limited(
    root: Path, env: dict[str, str], check: Check, output: Path, seconds: float
) -> int | None:
    """Run CHECK into the file OUTPUT; its exit code, or None when time ran out."""
    end = time.monotonic() + seconds
    with output.open("wb") as out:
        for command in check.run:
            out.write(f"$ {command}\n".encode())
            out.flush()
            process = subprocess.Popen(
                _argv(command),
                cwd=root,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            try:
                code = process.wait(timeout=max(end - time.monotonic(), 0))
            except subprocess.TimeoutExpired:
                _stop(process)
                return None
            except BaseException:  # Ctrl-C: the session of the check does not get it
                _stop(process)
                raise
            if code:
                return code
    return 0


def _stop(process: subprocess.Popen[bytes]) -> None:
    """End a check and everything it started."""
    if platform.system() == "Windows":
        process.kill()
    else:
        os.killpg(process.pid, signal.SIGKILL)
    process.wait()


def red_master(root: Path) -> str:
    """The link of the newest test run on master if it failed; empty when unknown."""
    argv = ["gh", "run", "list", "--branch", "master", "--event", "push", "--limit", "10"]
    argv += ["--json", "conclusion,url,workflowName,status"]
    try:
        done = subprocess.run(
            argv, cwd=root, capture_output=True, text=True, timeout=5, check=False
        )
        runs = json.loads(done.stdout or "[]")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return ""
    for one in runs:
        if one["workflowName"] in ("test", "ci") and one["status"] == "completed":
            return one["url"] if one["conclusion"] == "failure" else ""
    return ""
