"""Which jobs a CI run starts, from `.github/ci.toml` and the event.

- A push to master, or a tag, runs every check on every OS. It is the final test
  of what the pre-push hooks let through.
- A pull request that reaches this point is from a fork or Dependabot (ci.yml
  skips the others), or goes into master. The first gets the push checks on
  Linux, all of them; the second every check on Linux, before the merge.
- A manual run is every check on Linux.
- Each OS runs the first Python of a check; any further Python runs on the
  first OS only.
- On MolCrafts, a push to master publishes what each check with a `dashboard`
  record measured, from its first leg.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from molcrafts_ci.config import OSES, Check, Config


@dataclass(frozen=True)
class Event:
    """The facts about a run that decide its jobs (GitHub's `github` context)."""

    name: str
    ref: str
    upstream: bool = True  # in MolCrafts, not in a fork
    base: str = ""  # the branch a pull request goes into

    @classmethod
    def from_environment(cls) -> Event:
        return cls(
            name=os.environ.get("GITHUB_EVENT_NAME", ""),
            ref=os.environ.get("GITHUB_REF", ""),
            upstream=os.environ.get("GITHUB_REPOSITORY_OWNER", "") == "MolCrafts",
            base=os.environ.get("GITHUB_BASE_REF", ""),
        )

    @property
    def master(self) -> bool:
        return self.name == "push" and self.ref == "refs/heads/master"

    @property
    def final(self) -> bool:
        return self.master or (self.name == "push" and self.ref.startswith("refs/tags/"))

    @property
    def quick(self) -> bool:
        return self.name == "pull_request" and self.base != "master"


@dataclass(frozen=True)
class Leg:
    """One job: a check on one OS with one Python."""

    check: Check
    os: str
    python: str
    partners: bool = False
    project: str = ""  # the dashboard project it publishes to

    @property
    def name(self) -> str:
        label = [self.os] if len(self.check.os) > 1 else []
        label += [self.python] if len(self.check.python) > 1 else []
        return f"{self.check.name} ({', '.join(label)})" if label else self.check.name

    def row(self) -> dict[str, Any]:
        """The matrix row ci.yml reads."""
        check = self.check
        return {
            "name": self.name,
            "check": check.name,
            "runs-on": OSES[self.os],
            "python": self.python,
            **self._node(),
            **self._go(),
            "rust": check.rust,
            "wasm": check.wasm,
            "partners": self.partners,
            "junit": check.junit or "",
            "cargo-test": check.cargo_test or "",
            "coverage": check.coverage or "",
            "dashboard": self.project,
            "record": check.dashboard or "",
            "setup": check.setup or "",
            "timeout": check.timeout,
            "cache": "\n".join(check.cache),
        }

    def _node(self) -> dict[str, str]:
        node = self.check.node or ""
        file = node if node.endswith(".nvmrc") else ""
        lockfile = (Path(file).parent / "package-lock.json").as_posix() if node else ""
        return {
            "node-version": "" if file else node,
            "node-version-file": file,
            "node-lockfile": lockfile,
        }

    def _go(self) -> dict[str, str]:
        go = self.check.go or ""
        file = go if go.endswith("go.mod") else ""
        return {"go-version": "" if file else go, "go-version-file": file}


class Plan:
    """The jobs of one run."""

    def __init__(self, config: Config, event: Event, *, release: bool = False) -> None:
        self.config = config
        self.event = event
        self.release = release

    @property
    def stages(self) -> tuple[str, ...]:
        if self.release:
            return ("release",)
        return ("push",) if self.event.quick else ("push", "master")

    def legs(self) -> list[Leg]:
        """One leg per check, OS and Python."""
        return [leg for c in self.config.checks if c.stage in self.stages for leg in self._of(c)]

    def _of(self, check: Check) -> list[Leg]:
        first, *rest = check.python or ("",)
        pairs = [(name, first) for name in check.os] + [(check.os[0], python) for python in rest]
        if not (self.event.final or self.release):
            pairs = [pair for pair in pairs if pair[0] == "linux"]
        partners = bool(self.config.partners) and check.stage != "release"
        return [
            Leg(check, name, python, partners, self._project(check) if i == 0 else "")
            for i, (name, python) in enumerate(pairs)
        ]

    def _project(self, check: Check) -> str:
        """Where CHECK publishes what it measured, if this run is history."""
        dashboard = self.config.dashboard
        publishes = dashboard and check.dashboard and self.event.upstream and self.event.master
        return dashboard.project if dashboard and publishes else ""
