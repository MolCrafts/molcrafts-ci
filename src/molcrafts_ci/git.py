"""git in one directory, as checks and hooks need it."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path


class Git:
    """The repository at ROOT, whatever repository a hook is running for."""

    def __init__(self, root: Path) -> None:
        self.root = root

    @staticmethod
    def environment() -> dict[str, str]:
        """os.environ without the variables git exports to a hook (GIT_DIR, ...).

        Left in place, every git a check runs, and every git a build tool spawns,
        would act on the repository being committed instead of its own directory.
        """
        names = subprocess.run(
            ["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, check=False
        ).stdout.split()
        env = {key: value for key, value in os.environ.items() if key not in names}
        return env | {"GIT_TERMINAL_PROMPT": "0"}

    def read(self, *args: str) -> str | None:
        """What git prints; None when it fails, which is not the same as nothing."""
        done = subprocess.run(
            ["git", *args],
            cwd=self.root,
            env=self.environment(),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="surrogateescape",
            check=False,
        )
        return done.stdout.strip() if done.returncode == 0 else None

    def run(self, *args: str) -> bool:
        """Run git with its messages shown; whether it succeeded."""
        done = subprocess.run(["git", *args], cwd=self.root, env=self.environment(), check=False)
        return done.returncode == 0

    def clean_tree(self) -> str | None:
        """The files of HEAD as one hash; None when a tracked file differs from it."""
        if self.read("status", "--porcelain", "--untracked-files=no") != "":
            return None
        return self.read("rev-parse", "HEAD^{tree}")

    def describe(self) -> str:
        """`dev @ 1a2b3c4` for a checkout, or why it is not one."""
        if not (self.root / ".git").exists():
            return "not a git checkout"
        branch = self.read("rev-parse", "--abbrev-ref", "HEAD") or "?"
        commit = self.read("rev-parse", "--short", "HEAD") or "?"
        dirty = self.read("status", "--porcelain", "--untracked-files=no")
        name = "detached" if branch == "HEAD" else branch
        return f"{name} @ {commit}{' (local changes)' if dirty else ''}"
