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

    @property
    def final(self) -> bool:
        return self.name == "push" and (
            self.ref == "refs/heads/master" or self.ref.startswith("refs/tags/")
        )


def legs(config: Config, event: Event, *, release: bool = False) -> list[dict[str, Any]]:
    """The matrix rows: one per check, OS and Python."""
    quick = event.name == "pull_request" and event.base != "master"
    stages = ("push",) if quick else ("push", "master")
    if release:
        stages = ("release",)
    publishing = bool(config.dashboard and event.upstream and event.ref == "refs/heads/master")
    publishing = publishing and event.name == "push"
    rows: list[dict[str, Any]] = []
    for check in config.checks:
        if check.stage not in stages:
            continue
        expanded = _expand(check)
        if not (event.final or release):
            expanded = [leg for leg in expanded if leg[0] == "linux"]
        for i, (os_name, python) in enumerate(expanded):
            rows.append(_row(config, check, os_name, python, dashboard=publishing and i == 0))
    return rows


def _expand(check: Check) -> list[tuple[str, str]]:
    pythons = check.python or ("",)
    first, *rest = pythons
    return [(os_name, first) for os_name in check.os] + [(check.os[0], p) for p in rest]


def _row(config: Config, check: Check, os_name: str, python: str, *, dashboard: bool) -> dict:
    label = []
    if len(check.os) > 1:
        label.append(os_name)
    if len(check.python) > 1:
        label.append(python)
    node_file = check.node if check.node and check.node.endswith(".nvmrc") else ""
    lockfile = (
        Path(node_file).parent / "package-lock.json" if node_file else Path("package-lock.json")
    )
    return {
        "name": f"{check.name} ({', '.join(label)})" if label else check.name,
        "check": check.name,
        "runs-on": OSES[os_name],
        "python": python,
        "node-version": "" if node_file else (check.node or ""),
        "node-version-file": node_file,
        "node-lockfile": lockfile.as_posix() if check.node else "",
        "rust": check.rust,
        "partners": bool(config.partners) and check.stage != "release",
        "junit": check.junit or "",
        "cargo-test": check.cargo_test or "",
        "coverage": check.coverage or "",
        "dashboard": config.dashboard.project if dashboard and check.dashboard else "",
        "record": check.dashboard or "",
        "setup": check.setup or "",
        "timeout": check.timeout,
        "cache": "\n".join(check.cache),
    }
