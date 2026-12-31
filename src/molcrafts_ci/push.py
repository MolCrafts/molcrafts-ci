"""`molci push`, the pre-push hook: what GitHub would call broken does not get there.

It runs every check the pushed files can break, with every Python, to the end.
A failure, a missing tool and a check that hangs all stop the push. A check that
passed on exactly these files is not repeated (passed.py).
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

from molcrafts_ci.config import TEST_WORKFLOWS, Check, Config
from molcrafts_ci.git import Git
from molcrafts_ci.log import Log, stderr
from molcrafts_ci.run import Runner

MINUTE = 60
NOT_FOUND = 127  # what a shell returns for a command that does not exist
TAIL = 40  # lines of a failed check to print


class PrePush:
    """One push, as pre-commit describes it in PRE_COMMIT_FROM_REF and PRE_COMMIT_TO_REF."""

    def __init__(self, root: Path, config: Config, *, log: Log = stderr) -> None:
        self.root = root
        self.config = config
        self.log = log
        self.git = Git(root)
        self.runner = Runner(root, config, log=log)
        self.old = os.environ.get("PRE_COMMIT_FROM_REF", "")
        self.new = os.environ.get("PRE_COMMIT_TO_REF", "HEAD")

    def run(self) -> int:
        """Test what this push changes; 1 when that must not be pushed."""
        if not self.new.strip("0"):  # the remote branch is deleted
            return 0
        if self.git.read("branch", "--remotes", "--contains", self.new):
            return 0  # it was tested when it got there
        if self._commit(self.new) != self._commit("HEAD"):
            self.log("molci: the pushed commit is not the current one; check it out to test it")
            return 1
        if missing := self.git.read("ls-files", "--others", "--exclude-standard"):
            names = ", ".join(missing.splitlines()[:5])
            self.log(f"molci: not committed, so GitHub will not have it: {names}")
        checks = self.config.affected_by(self.changed())
        if checks:
            self.runner.workspace.fetch()
        else:
            self.log("molci: no check is affected by this push")
        if not all(map(self._passed, checks)):
            return 1
        if red := self.red_master():
            self.log(f"molci: master is red, fix that first: {red}")
        return 0

    def changed(self) -> list[str] | None:
        """The files this push changes; None when that is unknown (then all did)."""
        old = self.old if self.old.strip("0") else self._branch_point()
        if not old or not self._commit(old):
            return None
        # A moved file changes both of its folders; -z keeps git from quoting names.
        listed = self.git.read("diff", "--name-only", "--no-renames", "-z", old, self.new)
        return None if listed is None else [name for name in listed.split("\0") if name]

    def red_master(self) -> str:
        """The link of the newest test run on master if it failed; empty when unknown."""
        argv = ["gh", "run", "list", "--branch", "master", "--event", "push", "--limit", "10"]
        argv += ["--json", "conclusion,url,workflowName,status"]
        try:
            done = subprocess.run(
                argv, cwd=self.root, capture_output=True, text=True, timeout=5, check=False
            )
            runs = json.loads(done.stdout or "[]")
        except (OSError, ValueError, subprocess.TimeoutExpired):
            return ""
        for one in runs:
            if one["workflowName"] in TEST_WORKFLOWS and one["status"] == "completed":
                return one["url"] if one["conclusion"] == "failure" else ""
        return ""

    def _commit(self, ref: str) -> str | None:
        return self.git.read("rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")

    def _branch_point(self) -> str | None:
        """Where a branch the remote does not have yet left one that it has."""
        for branch in ("origin/dev", "origin/master", "origin/main"):
            if base := self.git.read("merge-base", self.new, branch):
                return base
        return None

    def _passed(self, check: Check) -> bool:
        """Run CHECK unless there is no need to; whether it lets the push through."""
        if check.github_only:
            self.log(f"molci: {check.name} runs on GitHub only: {check.github_only}")
            return True
        if self.runner.passed.knows(check):
            self.log(f"molci: {check.name} passed before on these files")
            return True
        logs = self.runner.passed.directory()
        if logs is None:
            raise RuntimeError(f"{self.root.resolve()} is not in a git repository")
        start, output = time.monotonic(), logs / f"{check.name}.log"
        for python in check.pythons:
            code = self.runner.run_limited(check, python, output, check.timeout * MINUTE)
            if code != 0:
                self._explain(check, code, output)
                return False
        self.runner.passed.add(check)
        self.log(f"molci: {check.name} passed in {time.monotonic() - start:.0f} s")
        return True

    def _explain(self, check: Check, code: int | None, output: Path) -> None:
        self.log("\n".join(output.read_text("utf-8", "replace").splitlines()[-TAIL:]))
        if code is None:
            why = f"did not end within {check.timeout} minutes"
        elif code == NOT_FOUND:
            why = "needs a tool this machine does not have; install it"
        else:
            why = f"failed (exit {code})"
        self.log(f"molci: {check.name} {why}; all output: {output}")
        self.log(f"molci: repeat it with `molci check {check.name}`, then push again")
