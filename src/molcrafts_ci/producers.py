"""Who made a snapshot: the machine and the GitHub Actions run."""

from __future__ import annotations

import os
import platform
from datetime import UTC, datetime

from molcrafts_ci.manifest import Source


def detect_profile() -> str:
    """Machine identity, so one project's history stays comparable within a runner."""
    machine = {"AMD64": "x86_64", "arm64": "aarch64"}.get(platform.machine(), platform.machine())
    return f"{platform.system().lower()}-{machine}"


def github_source(*, require_commit: bool = False) -> Source:
    """Provenance from the GitHub Actions environment."""
    commit = os.environ.get("GITHUB_SHA")
    if require_commit and not commit:
        raise ValueError(
            "GITHUB_SHA is unset; a tracked snapshot would be published under a "
            "placeholder commit and collide with every other run that did the same"
        )
    run = os.environ.get("GITHUB_RUN_ID")
    attempt = os.environ.get("GITHUB_RUN_ATTEMPT")
    return Source(
        repository=os.environ.get("GITHUB_REPOSITORY", "unknown/unknown"),
        commit=commit or "0" * 40,
        ref=os.environ.get("GITHUB_REF"),
        workflow_run=int(run) if run else None,
        run_attempt=int(attempt) if attempt else None,
        timestamp=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
