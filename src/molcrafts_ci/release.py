"""What a release needs beyond building: its version, and a commit that passed `ci`."""

from __future__ import annotations

import json
import os
import re
import time
import tomllib
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from molcrafts_ci.config import TEST_WORKFLOWS
from molcrafts_ci.git import Git
from molcrafts_ci.log import Log, stderr

VERSION_LINE = re.compile(r'^(?P<lead>\s*(?:__version__|version)\s*=\s*)"(?P<version>[^"]+)"', re.M)
PATIENCE = 90 * 60  # seconds to wait for ci


def dist_version(dist: Path) -> str:
    """The single version of the wheels and sdists in DIST."""
    versions = set()
    for path in dist.iterdir():
        if path.suffix == ".whl":
            versions.add(path.name.split("-")[1])
        elif path.name.endswith(".tar.gz"):
            versions.add(path.name.removesuffix(".tar.gz").rsplit("-", 1)[1])
    if len(versions) != 1:
        raise RuntimeError(f"{dist} holds {len(versions)} versions: {sorted(versions) or 'none'}")
    return versions.pop()


def file_version(path: Path) -> str:
    """The version a Cargo.toml, a pyproject.toml or a `version = "..."` file states."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".toml":
        data = tomllib.loads(text)
        for table in (
            data.get("package"),
            data.get("workspace", {}).get("package"),
            data.get("project"),
        ):
            if isinstance(table, dict) and isinstance(table.get("version"), str):
                return table["version"]
        raise RuntimeError(f"{path} states no version")
    match = VERSION_LINE.search(text)
    if not match:
        raise RuntimeError(f'no `version = "..."` line in {path}')
    return match["version"]


@dataclass(frozen=True)
class Release:
    """VERSION, about to be published from a commit of a GitHub repository."""

    version: str
    ref: str
    repository: str
    sha: str
    token: str = field(repr=False)
    log: Log = stderr

    @classmethod
    def from_environment(cls, version: str) -> Release:
        names = ("GITHUB_REF", "GITHUB_REPOSITORY", "GITHUB_SHA", "GITHUB_TOKEN")
        return cls(version, *(os.environ.get(name, "") for name in names))

    def require_ready(self) -> None:
        """On a `v*` tag: the tag is VERSION, is on master, and its commit passed ci.

        The push to master ran ci, so this waits for that run instead of repeating
        it. Any other ref is a dry run of the release and passes.
        """
        if not self.ref.startswith("refs/tags/"):
            self.log(f"{self.ref} is not a tag: a dry run, version {self.version}")
            return
        tag = self.ref.removeprefix("refs/tags/")
        if tag != f"v{self.version}":
            raise RuntimeError(f"the tag is {tag}, the version is {self.version}")
        if not Git(Path()).run("merge-base", "--is-ancestor", "HEAD", "origin/master"):
            raise RuntimeError(f"{tag} is not on master; merge dev into master and tag that")
        self.wait_for_ci()
        self.log(f"{tag} is ready")

    def wait_for_ci(self, *, timeout: float = PATIENCE) -> None:
        """Return once the newest `ci` run of the commit succeeded; raise if it did not."""
        short, deadline = self.sha[:7], time.monotonic() + timeout
        while True:
            runs = sorted(self.ci_runs(), key=lambda run: run["created_at"])
            latest = runs[-1] if runs else None
            if latest and latest["status"] == "completed":
                if latest["conclusion"] != "success":
                    raise RuntimeError(f"{short}: ci {latest['conclusion']}: {latest['html_url']}")
                self.log(f"{short}: ci passed ({latest['html_url']})")
                return
            state = "ci to start" if latest is None else f"ci ({latest['html_url']})"
            if time.monotonic() > deadline:
                raise RuntimeError(f"{short}: gave up waiting for {state}")
            self.log(f"waiting for {state}")
            time.sleep(60)

    def ci_runs(self) -> list[dict]:
        """The push-triggered runs of the `ci` workflow for the commit."""
        request = urllib.request.Request(
            f"https://api.github.com/repos/{self.repository}/actions/runs"
            f"?head_sha={self.sha}&event=push&per_page=100",
            headers={
                "Authorization": f"Bearer {self.token}",
                "Accept": "application/vnd.github+json",
            },
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            runs = json.load(response)["workflow_runs"]
        return [run for run in runs if run["name"] in TEST_WORKFLOWS]
