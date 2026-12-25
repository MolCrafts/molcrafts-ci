"""The record that a commit passed its local hooks: `refs/molci/<commit>` on GitHub.

The last pre-push hook of a repository, `molci-verified`, pushes it. It runs only
when every hook before it passed (`fail_fast: true` in .pre-commit-config.yaml).
A pull request whose head has the record is not tested again on GitHub; one
without it (a fork, Dependabot, a clone without hooks, `git push --no-verify`)
is tested there on Linux. Only people who can push to the repository can push a
record.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

NAMESPACE = "refs/molci"


def _git(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    # A hook exports GIT_DIR and friends for the push it guards; they still name ROOT.
    return subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, encoding="utf-8", check=False
    )


def objection(root: Path, env: dict[str, str]) -> str:
    """Why this push proves nothing about its commit; empty when it does."""
    pushed = env.get("PRE_COMMIT_TO_REF", "")
    if not pushed or not env.get("PRE_COMMIT_REMOTE_NAME"):
        return "not run by a pre-push hook"
    if env.get("SKIP"):
        return f"hooks were skipped (SKIP={env['SKIP']})"
    head = _git(root, "rev-parse", "HEAD").stdout.strip()
    if _git(root, "rev-parse", f"{pushed}^{{commit}}").stdout.strip() != head:
        return "the pushed commit is not the one checked out"
    if _git(root, "status", "--porcelain", "--untracked-files=normal").stdout.strip():
        return "the working tree has uncommitted changes"
    return ""


def record(root: Path) -> int:
    """Push the record. A push is never stopped for want of it: GitHub tests instead."""
    env = dict(os.environ)
    why = objection(root, env)
    if not why:
        head = _git(root, "rev-parse", "HEAD").stdout.strip()
        got = _git(
            root,
            "push",
            "--no-verify",
            "--quiet",
            env["PRE_COMMIT_REMOTE_NAME"],
            f"{head}:{NAMESPACE}/{head}",
        )
        if got.returncode == 0:
            print(f"recorded {head}: GitHub does not test it on Linux again")
            return 0
        why = got.stderr.strip() or "git push failed"
    print(f"no record, GitHub tests this commit on Linux: {why}", file=sys.stderr)
    return 0


def recorded(remote: str, commit: str) -> bool:
    """REMOTE has the record of COMMIT."""
    got = _git(Path.cwd(), "ls-remote", remote, f"{NAMESPACE}/{commit}")
    return got.returncode == 0 and got.stdout.split("\t")[0] == commit
