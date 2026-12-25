"""The record of a locally verified commit, against real repositories."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

from molcrafts_ci import verified

ROOT = Path(__file__).resolve().parent.parent


def git(cwd: Path, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    done = subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True)
    return done.stdout.decode().strip()


@pytest.fixture
def clone(tmp_path, monkeypatch):
    for name in [k for k in os.environ if k.startswith(("GIT_", "PRE_COMMIT"))] + ["SKIP"]:
        monkeypatch.delenv(name, raising=False)
    git(tmp_path, "init", "-q", "--bare", "remote.git")
    git(tmp_path, "clone", "-q", "remote.git", "clone")
    root = tmp_path / "clone"
    git(root, "config", "user.name", "t")
    git(root, "config", "user.email", "t@example.com")
    (root / "a").write_text("1")
    git(root, "add", "a")
    git(root, "commit", "-qm", "one")
    monkeypatch.setenv("PRE_COMMIT_REMOTE_NAME", "origin")
    monkeypatch.setenv("PRE_COMMIT_TO_REF", git(root, "rev-parse", "HEAD"))
    return root


def has_record(root: Path) -> bool:
    remote = str(root.parent / "remote.git")
    return verified.recorded(remote, git(root, "rev-parse", "HEAD"))


def test_a_verified_push_is_recorded(clone):
    assert not has_record(clone)
    assert verified.record(clone) == 0
    assert has_record(clone)


@pytest.mark.parametrize("reason", ["skip", "dirty", "other-commit", "no-hook"])
def test_a_push_that_proves_nothing_is_not_recorded(clone, monkeypatch, reason):
    if reason == "skip":
        monkeypatch.setenv("SKIP", "tests")
    elif reason == "dirty":
        (clone / "a").write_text("2")
    elif reason == "other-commit":
        (clone / "a").write_text("2")
        git(clone, "commit", "-qam", "two")
    else:
        monkeypatch.delenv("PRE_COMMIT_TO_REF")
    assert verified.record(clone) == 0  # the push goes on; GitHub tests the commit
    assert not has_record(clone)


@pytest.mark.parametrize("profile", ["", "rust-python"])
@pytest.mark.parametrize("known", [True, False])
def test_github_skips_a_pull_request_with_a_record(clone, tmp_path, known, profile):
    if known:
        verified.record(clone)
    env = {k: v for k, v in os.environ.items() if not k.startswith("CI_")}
    env |= {
        "CI_OWNER": "MolCrafts",
        "CI_REPOSITORY": "MolCrafts/molpy",
        "CI_EVENT": "pull_request",
        "CI_WORKFLOW": "test",
        "CI_REF": "refs/pull/1/merge",
        "CI_PR_HEAD": "MolCrafts/molpy",
        "CI_PR_HEAD_REF": "topic",
        "CI_PR_HEAD_SHA": git(clone, "rev-parse", "HEAD"),
        "CI_REMOTE": str(tmp_path / "remote.git"),
        "CI_PROFILE": profile,
        "GITHUB_OUTPUT": str(tmp_path / "out"),
    }
    script = ROOT / "actions/ci-context/context.sh"
    subprocess.run(["bash", str(script)], env=env, check=True, capture_output=True)
    out = dict(line.split("=", 1) for line in (tmp_path / "out").read_text().splitlines())
    skipped = out["validate"] == "false" if profile else out["skip-pr"] == "true"
    assert skipped is known
