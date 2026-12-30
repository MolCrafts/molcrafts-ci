"""Partner repositories, checked out next to this one as `../<name>`.

CI fetches each partner at the branch, tag or commit `.github/ci.toml` names. Locally
the sibling checkout a developer already has is used as it is; `molci check`
says which branch and commit that is, so a difference from CI is visible
rather than silent.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from molcrafts_ci.config import Config, Partner
from molcrafts_ci.git import Git

Log = Callable[[str], None]


def stderr(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


class Workspace:
    """A repository and the partners its configuration names."""

    def __init__(self, root: Path, config: Config, *, log: Log = stderr) -> None:
        self.root = root
        self.config = config
        self.log = log

    def directory(self, partner: Partner) -> Path:
        return self.root.resolve().parent / partner.name

    def fetch(self) -> None:
        """Clone every partner that is not checked out yet; leave existing ones alone."""
        for partner in self.config.partners:
            if self.directory(partner).exists():
                self._describe(partner)
            else:
                self._clone(partner)

    def require(self) -> None:
        """Fail unless every partner is checked out; say which state each one is in."""
        missing = []
        for partner in self.config.partners:
            if self.directory(partner).exists():
                self._describe(partner)
            else:
                missing.append(f"../{partner.name}")
        if missing:
            raise RuntimeError(
                f"missing partner checkout {', '.join(missing)}; run `molci partners` to clone it"
            )

    def rust_toolchains(self) -> list[str]:
        """Install each pinned Rust toolchain; return the cargo workspaces to cache."""
        here = self.root.resolve()
        workspaces = []
        for path in [here, *map(self.directory, self.config.partners)]:
            name = os.path.relpath(path, here)
            if (path / "rust-toolchain.toml").is_file() or (path / "rust-toolchain").is_file():
                self.log(f"rust: toolchain of {name}")
                subprocess.run(["rustup", "toolchain", "install"], cwd=path, check=True)
            if (path / "Cargo.toml").is_file():
                workspaces.append(f"{Path(name).as_posix()} -> target")
        return workspaces

    def _describe(self, partner: Partner) -> None:
        state = Git(self.directory(partner)).describe()
        self.log(f"{partner.name}: ../{partner.name} is {state} (CI uses {partner.ref})")

    def _clone(self, partner: Partner) -> None:
        source, dest = f"{partner.repository}@{partner.ref}", self.directory(partner)
        self.log(f"{partner.name}: cloning {source} into ../{partner.name}")
        # Renamed when complete: worktrees side by side may need the same partner.
        new = dest.with_name(f".{partner.name}.{os.getpid()}")
        new.mkdir(exist_ok=True)
        git = Git(new)
        # Not `git clone --branch`: that takes no commit.
        complete = (
            git.run("init", "--quiet")
            and git.run("remote", "add", "origin", partner.url)
            and git.run("fetch", "--quiet", "--depth", "1", "origin", partner.ref)
            and git.run("checkout", "--quiet", "--detach", "FETCH_HEAD")
        )
        if not complete:
            shutil.rmtree(new, ignore_errors=True)
            raise RuntimeError(f"cannot clone {source}")
        try:
            new.rename(dest)
        except OSError:  # another worktree was faster
            shutil.rmtree(new, ignore_errors=True)
