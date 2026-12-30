"""`molci push`, the pre-push hook: quick rather than complete, master tests everything.

It runs the push checks whose `paths` changed and gives them BUDGET seconds in
all. A check that fails stops the push. One that runs out of time, or lacks a
tool on this machine, does not; it is named and left to master.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from collections.abc import Sequence
from pathlib import Path

from molcrafts_ci.config import TEST_WORKFLOWS, Check, Config
from molcrafts_ci.git import Git
from molcrafts_ci.run import Runner
from molcrafts_ci.workspace import Log, stderr

BUDGET = 300  # seconds for all checks of one push
NOT_FOUND = 127  # what a shell returns for a command that does not exist
TAIL = 40  # lines of a failed check to print


class PrePush:
    """One push, as pre-commit describes it in PRE_COMMIT_FROM_REF and PRE_COMMIT_TO_REF."""

    def __init__(
        self, root: Path, config: Config, *, budget: float = BUDGET, log: Log = stderr
    ) -> None:
        self.root = root
        self.config = config
        self.budget = budget
        self.log = log
        self.git = Git(root)
        self.runner = Runner(root, config, log=log)
        self.old = os.environ.get("PRE_COMMIT_FROM_REF", "")
        self.new = os.environ.get("PRE_COMMIT_TO_REF", "HEAD")

    def run(self) -> int:
        """Test what this push changes; 1 when that must not be pushed."""
        if not self.new.strip("0"):  # the remote branch is deleted
            return 0
        if self._commit(self.new) != self._commit("HEAD"):
            self.log(
                "molci: the pushed commit is not checked out, so nothing is tested; master tests it"
            )
            return 0
        checks = self.checks()
        if checks:
            self.runner.workspace.fetch()
        if not self._passed(checks):
            return 1
        if not checks:
            self.log("molci: no check is affected by this push")
        if red := self.red_master():
            self.log(f"molci: master is red, fix that first: {red}")
        return 0

    def checks(self) -> list[Check]:
        """The push checks this push affects."""
        files = self.changed()
        return [c for c in self.config.checks if c.stage == "push" and c.affected_by(files)]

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

    def _logs(self) -> Path:
        git_dir = self.git.read("rev-parse", "--absolute-git-dir")
        if git_dir is None:
            raise RuntimeError(f"{self.root.resolve()} is not in a git repository")
        logs = Path(git_dir) / "molci"
        logs.mkdir(exist_ok=True)
        return logs

    def _passed(self, checks: Sequence[Check]) -> bool:
        """Run CHECKS until one fails or the time is over; whether none failed."""
        logs, end = self._logs(), time.monotonic() + self.budget
        for i, check in enumerate(checks):
            start = time.monotonic()
            output = logs / f"{check.name}.log"
            code = self.runner.run_limited(check, output, end - start)
            if code is None:
                names = ", ".join(c.name for c in checks[i:])
                self.log(f"molci: stopped after {self.budget:.0f} s: {names}; master tests it")
                return True
            if code == NOT_FOUND:
                last = output.read_text("utf-8", "replace").strip().splitlines()[-1]
                self.log(f"molci: skipped {check.name}, a tool is missing; master tests it: {last}")
            elif code:
                self._explain(check, code, output)
                return False
            else:
                self.log(f"molci: {check.name} passed in {time.monotonic() - start:.0f} s")
        return True

    def _explain(self, check: Check, code: int, output: Path) -> None:
        self.log("\n".join(output.read_text("utf-8", "replace").splitlines()[-TAIL:]))
        self.log(f"molci: {check.name} failed (exit {code}); all output: {output}")
        self.log(f"molci: repeat it with `molci check {check.name}`")
