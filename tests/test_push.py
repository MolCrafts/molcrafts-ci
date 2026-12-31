"""`molci push`: nothing reaches GitHub that GitHub would then call broken."""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from molcrafts_ci.config import Config
from molcrafts_ci.push import PrePush
from molcrafts_ci.run import Runner

CONFIG = Config.parse({"check": {"test": {"run": "true"}}}, Path("ci.toml"))


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repository with a base commit, and a second one that changes `src/a`."""
    for name in [k for k in os.environ if k.startswith(("GIT_", "PRE_COMMIT"))]:
        monkeypatch.delenv(name)
    monkeypatch.setattr(PrePush, "red_master", lambda self: "")

    def git(*args: str) -> str:
        argv = ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args]
        done = subprocess.run(argv, cwd=tmp_path, check=True, capture_output=True, text=True)
        return done.stdout.strip()

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "base")
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", git("rev-parse", "HEAD"))
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a").write_text("a")
    git("add", "src")
    git("commit", "-qm", "change")
    monkeypatch.setenv("PRE_COMMIT_TO_REF", git("rev-parse", "HEAD"))
    return tmp_path


def push(repo: Path, **checks: dict) -> tuple[int, str]:
    logs: list[str] = []
    config = Config.parse({"check": checks}, Path("ci.toml"))
    code = PrePush(repo, config, log=logs.append).run()
    return code, "\n".join(logs)


def test_push_runs_everything_when_the_old_commit_is_unknown(repo: Path, monkeypatch) -> None:
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "0" * 40)
    push(repo, site={"run": "echo site >> ran", "paths": ["site/*"]})
    assert (repo / "ran").exists()


def test_push_of_a_new_branch_diffs_against_origin_dev(repo: Path, monkeypatch) -> None:
    base = subprocess.run(
        ["git", "rev-parse", "HEAD~1"], cwd=repo, check=True, capture_output=True, text=True
    ).stdout.strip()
    subprocess.run(["git", "update-ref", "refs/remotes/origin/dev", base], cwd=repo, check=True)
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "0" * 40)
    code, log = push(
        repo,
        src={"run": "echo src >> ran", "paths": ["src/*"]},
        site={"run": "echo site >> ran", "paths": ["site/*"]},
    )
    assert code == 0, log
    assert (repo / "ran").read_text().split() == ["src"]


def test_push_sees_a_moved_file_and_a_name_that_is_not_ascii(repo: Path, monkeypatch) -> None:
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
    (repo / "docs").mkdir()
    subprocess.run([*git, "mv", "src/a", "docs/a"], cwd=repo, check=True)
    (repo / "site").mkdir()
    (repo / "site/分子").write_text("x")
    subprocess.run([*git, "add", "site"], cwd=repo, check=True)
    subprocess.run([*git, "commit", "-qm", "move"], cwd=repo, check=True)
    monkeypatch.setenv("PRE_COMMIT_FROM_REF", "HEAD~1")
    monkeypatch.setenv("PRE_COMMIT_TO_REF", "HEAD")
    assert PrePush(repo, CONFIG).changed() == ["docs/a", "site/分子", "src/a"]


def test_a_diff_that_fails_is_unknown_and_not_empty(repo: Path, monkeypatch) -> None:
    monkeypatch.setenv("PRE_COMMIT_TO_REF", "no-such-commit")
    assert PrePush(repo, CONFIG).changed() is None


def test_push_deleting_a_remote_branch_tests_nothing(repo: Path, monkeypatch) -> None:
    monkeypatch.setenv("PRE_COMMIT_TO_REF", "0" * 40)
    code, log = push(repo, test={"run": "exit 1"})
    assert code == 0
    assert log == ""


def test_push_is_blocked_by_a_failure_and_shows_its_output(repo: Path) -> None:
    code, log = push(repo, bad={"run": "echo the reason; exit 3"}, later={"run": "touch ran"})
    assert code == 1
    assert "the reason" in log
    assert "molci check bad" in log
    assert not (repo / "ran").exists()


def test_push_names_a_red_master(repo: Path, monkeypatch) -> None:
    monkeypatch.setattr(PrePush, "red_master", lambda self: "https://example.com/run/1")
    assert (
        "master is red, fix that first: https://example.com/run/1"
        in push(repo, test={"run": "true"})[1]
    )


@pytest.mark.parametrize(("conclusion", "red"), [("failure", True), ("success", False)])
def test_red_master_reads_the_newest_finished_test_run(monkeypatch, conclusion, red) -> None:
    runs = [
        {"workflowName": "docs", "status": "completed", "conclusion": "failure", "url": "docs"},
        {"workflowName": "test", "status": "in_progress", "conclusion": "", "url": "running"},
        {"workflowName": "test", "status": "completed", "conclusion": conclusion, "url": "newest"},
    ]
    done = subprocess.CompletedProcess([], 0, stdout=json.dumps(runs))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: done)
    assert PrePush(Path(), CONFIG).red_master() == ("newest" if red else "")


def test_push_runs_every_check_whose_files_changed(repo: Path) -> None:
    code, log = push(
        repo,
        src={"run": "echo src >> ran", "paths": ["src/*"]},
        site={"run": "echo site >> ran", "paths": ["site/*"]},
        always={"run": "echo always >> ran"},
    )
    assert code == 0, log
    assert (repo / "ran").read_text().split() == ["src", "always"]


def test_push_runs_everything_for_a_file_no_check_names(repo: Path) -> None:
    push(
        repo,
        site={"run": "echo site >> ran", "paths": ["site/*"]},
        docs={"run": "echo docs >> ran", "paths": ["docs/*"]},
    )
    assert (repo / "ran").read_text().split() == ["site", "docs"]


def test_push_runs_every_declared_python(repo: Path) -> None:
    code, log = push(repo, t={"run": "echo $UV_PYTHON >> version", "python": ["3.12", "3.14"]})
    assert code == 0, log
    assert (repo / "version").read_text().split() == ["3.12", "3.14"]


def test_push_names_a_check_only_github_can_run(repo: Path) -> None:
    code, log = push(repo, features={"run": "touch ran", "github-only": "needs Docker"})
    assert code == 0
    assert "features runs on GitHub only: needs Docker" in log
    assert not (repo / "ran").exists()


def test_push_is_blocked_when_a_tool_is_missing(repo: Path) -> None:
    code, log = push(repo, wasm={"run": "no-such-tool-here"}, later={"run": "touch ran"})
    assert code == 1
    assert "wasm needs a tool this machine does not have" in log
    assert "no-such-tool-here" in log
    assert not (repo / "ran").exists()


def test_push_is_blocked_by_a_hanging_check_and_ends_all_it_started(
    repo: Path, monkeypatch
) -> None:
    monkeypatch.setattr("molcrafts_ci.push.MINUTE", 1)
    code, log = push(
        repo,
        slow={"run": "(sleep 3; touch survived) & sleep 60", "timeout": 1},
        later={"run": "touch ran"},
    )
    assert code == 1
    assert "slow did not end within 1 minutes" in log
    time.sleep(3)
    assert not (repo / "survived").exists()
    assert not (repo / "ran").exists()


def test_push_of_a_commit_that_is_not_checked_out_is_blocked(repo: Path, monkeypatch) -> None:
    monkeypatch.setenv("PRE_COMMIT_TO_REF", os.environ["PRE_COMMIT_FROM_REF"])
    code, log = push(repo, test={"run": "touch ran"})
    assert code == 1
    assert "check it out" in log
    assert not (repo / "ran").exists()


def test_push_of_a_commit_the_remote_has_tests_nothing(repo: Path, monkeypatch) -> None:
    old = os.environ["PRE_COMMIT_FROM_REF"]
    subprocess.run(["git", "update-ref", "refs/remotes/origin/dev", old], cwd=repo, check=True)
    monkeypatch.setenv("PRE_COMMIT_TO_REF", old)
    assert push(repo, test={"run": "exit 1"})[0] == 0


COUNT = {"run": "echo x >> .git/count"}


def test_push_does_not_repeat_what_passed_on_the_same_files(repo: Path) -> None:
    assert push(repo, test=COUNT)[0] == 0
    code, log = push(repo, test=COUNT)
    assert code == 0
    assert "test passed before on these files" in log
    assert (repo / ".git/count").read_text().split() == ["x"]


def test_push_repeats_a_check_when_its_command_or_a_file_changed(repo: Path) -> None:
    push(repo, test=COUNT)
    push(repo, test={"run": "echo x >>  .git/count"})
    (repo / "src/a").write_text("b")  # not committed: nothing is known about this
    push(repo, test=COUNT)
    push(repo, test=COUNT)
    assert (repo / ".git/count").read_text().split() == ["x"] * 4


def test_check_remembers_for_the_push(repo: Path) -> None:
    config = Config.parse({"check": {"test": COUNT}}, Path("ci.toml"))
    assert Runner(repo, config, log=lambda _: None).run(config.checks) == 0
    assert "test passed before" in push(repo, test=COUNT)[1]
