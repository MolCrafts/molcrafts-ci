"""Which checks passed on which files, so that a push does not repeat them.

A long push may lose its connection while the checks run. The second one then goes
through at once, and so does one after `molci check`.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from molcrafts_ci.config import Check
from molcrafts_ci.git import Git
from molcrafts_ci.workspace import Workspace


class Passed:
    """The last pass of each check, in the git directory of this worktree."""

    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace

    def knows(self, check: Check) -> bool:
        """Whether CHECK, as it is written now, passed on the files as they are now."""
        key, record = self._key(check), self._record(check)
        return bool(key and record and record.is_file() and record.read_text("utf-8") == key)

    def add(self, check: Check) -> None:
        if (key := self._key(check)) and (record := self._record(check)):
            record.write_text(key, "utf-8")

    def directory(self) -> Path | None:
        """Where the records and the logs are; None outside a git repository."""
        git_dir = Git(self.workspace.root).read("rev-parse", "--absolute-git-dir")
        if git_dir is None:
            return None
        directory = Path(git_dir) / "molci"
        directory.mkdir(exist_ok=True)
        return directory

    def _record(self, check: Check) -> Path | None:
        directory = self.directory()
        return directory / f"{check.name}.passed" if directory else None

    def _key(self, check: Check) -> str | None:
        """What the result depends on; None when some of it is not committed."""
        config = self.workspace.config
        roots = [self.workspace.root, *map(self.workspace.directory, config.partners)]
        trees = [Git(root).clean_tree() for root in roots]
        if None in trees:
            return None
        return hashlib.sha256(repr((check, config.env, trees)).encode()).hexdigest()
