from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

import pytest

from molcrafts_ci import run
from molcrafts_ci.cli import main
from molcrafts_ci.config import Config, ConfigError, Partner
from molcrafts_ci.push import PrePush
from molcrafts_ci.run import Runner
from molcrafts_ci.workspace import Workspace

CONFIG = Config.parse(
    {
        "env": {"GREETING": "hello"},
        "check": {
            "lint": {"run": "echo lint >> log", "stage": "master"},
            "test": {
                "run": ['echo "$GREETING $UV_PYTHON" >> log', "false | cat", "echo never >> log"]
            },
            "published": {"run": "echo published >> log", "stage": "release"},
        },
    },
    Path("ci.toml"),
)


@pytest.mark.parametrize("git_path", ["cmd/git.exe", "mingw64/bin/git.exe", "bin/git.exe"])
def test_windows_resolves_git_bash_instead_of_wsl(tmp_path, monkeypatch, git_path):
    executable = tmp_path / git_path
    executable.parent.mkdir(parents=True, exist_ok=True)
    executable.touch()
    bash = tmp_path / "bin/bash.exe"
    bash.parent.mkdir(exist_ok=True)
    bash.touch()
    monkeypatch.setattr(run.platform, "system", lambda: "Windows")
    monkeypatch.setattr(
        run.shutil, "which", lambda name: str(executable) if name == "git" else "WSL"
    )
    assert run.bash_executable() == str(bash)


def test_windows_without_git_bash_fails_actionably(monkeypatch):
    monkeypatch.setattr(run.platform, "system", lambda: "Windows")
    monkeypatch.setattr(run.shutil, "which", lambda name: None)
    with pytest.raises(RuntimeError, match="Git Bash is required"):
        run.bash_executable()


def test_select_by_name_or_everything_but_release() -> None:
    assert [c.name for c in CONFIG.select(["test"])] == ["test"]
    assert [c.name for c in CONFIG.select()] == ["lint", "test"]
    with pytest.raises(ConfigError, match="no \\[check.docs\\]"):
        CONFIG.select(["docs"])


def test_runs_commands_in_order_with_env_and_stops_at_a_failure(tmp_path: Path) -> None:
    logs: list[str] = []
    code = Runner(tmp_path, CONFIG, log=logs.append).run(CONFIG.select(), python="3.13")
    assert code == 1  # pipefail: `false | cat` fails
    assert (tmp_path / "log").read_text().splitlines() == ["lint", "hello 3.13"]
    assert logs[-1] == "molci: check `test` failed (exit 1): false | cat"


def test_missing_partner_is_named(tmp_path: Path) -> None:
    config = Config.parse(
        {"partners": {"nope": "MolCrafts/nope@dev"}, "check": {"t": {"run": "true"}}},
        Path("ci.toml"),
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    with pytest.raises(RuntimeError, match=r"missing partner checkout \.\./nope"):
        Runner(repo, config, log=lambda _: None).run(config.checks)


def test_existing_partner_reports_its_branch(tmp_path: Path) -> None:
    sibling = tmp_path / "molrs"
    subprocess.run(["git", "init", "-q", "-b", "dev", str(sibling)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(sibling),
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            "x",
        ],
        check=True,
    )
    config = Config.parse(
        {"partners": {"molrs": "MolCrafts/molrs@dev"}, "check": {"t": {"run": "true"}}},
        Path("ci.toml"),
    )
    repo = tmp_path / "repo"
    repo.mkdir()
    logs: list[str] = []
    assert Runner(repo, config, log=logs.append).run(config.checks) == 0
    assert logs[0].startswith("molrs: ../molrs is dev @ ")
    assert logs[0].endswith("(CI uses dev)")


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


def push(repo: Path, budget: float = 60, **checks: dict) -> tuple[int, str]:
    logs: list[str] = []
    config = Config.parse({"check": checks}, Path("ci.toml"))
    code = PrePush(repo, config, budget=budget, log=logs.append).run()
    return code, "\n".join(logs)


def test_push_runs_only_the_push_checks_whose_files_changed(repo: Path) -> None:
    code, log = push(
        repo,
        src={"run": "echo src >> ran", "paths": ["src/*"]},
        site={"run": "echo site >> ran", "paths": ["site/*"]},
        always={"run": "echo always >> ran"},
        full={"run": "echo full >> ran", "stage": "master"},
    )
    assert code == 0, log
    assert (repo / "ran").read_text().split() == ["src", "always"]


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


def test_check_repeats_a_push_with_the_same_python(tmp_path: Path) -> None:
    config = Config.parse(
        {"check": {"t": {"run": "echo $UV_PYTHON >> version", "python": ["3.12", "3.14"]}}},
        Path("ci.toml"),
    )
    assert Runner(tmp_path, config).run(config.checks) == 0
    assert Runner(tmp_path, config).run(config.checks, python="3.14") == 0
    assert (tmp_path / "version").read_text().split() == ["3.12", "3.14"]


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


def test_push_leaves_a_check_without_its_tool_to_master(repo: Path) -> None:
    code, log = push(repo, wasm={"run": "no-such-tool-here"}, later={"run": "touch ran"})
    assert code == 0
    assert "skipped wasm, a tool is missing" in log
    assert (repo / "ran").exists()


def test_push_ends_a_hanging_check_with_everything_it_started(repo: Path) -> None:
    code, log = push(
        repo,
        budget=1,
        slow={"run": "(sleep 3; touch survived) & sleep 60"},
        later={"run": "touch ran"},
    )
    assert code == 0
    assert "stopped after 1 s: slow, later; master tests it" in log
    time.sleep(3)
    assert not (repo / "survived").exists()
    assert not (repo / "ran").exists()


def test_push_of_another_commit_tests_nothing(repo: Path, monkeypatch) -> None:
    monkeypatch.setenv("PRE_COMMIT_TO_REF", os.environ["PRE_COMMIT_FROM_REF"])
    code, log = push(repo, test={"run": "exit 1"})
    assert code == 0
    assert "not checked out" in log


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


def test_check_release_runs_only_the_release_stage(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github/ci.toml").write_text(
        """[check.normal]
run = "touch normal"
[check.published]
stage = "release"
run = "touch published"
"""
    )
    assert main(["check", "--release", "--root", str(tmp_path)]) == 0
    assert (tmp_path / "published").exists() and not (tmp_path / "normal").exists()


def test_push_uses_the_first_declared_python(repo: Path) -> None:
    code, log = push(repo, t={"run": "echo $UV_PYTHON > version", "python": ["3.12", "3.14"]})
    assert code == 0, log
    assert (repo / "version").read_text() == "3.12\n"


def test_partners_are_cloned_at_their_commit_and_then_left_alone(tmp_path, monkeypatch) -> None:
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(tmp_path / "origin")]
    (tmp_path / "origin").mkdir()
    subprocess.run([*git, "init", "-q", "-b", "dev"], check=True)
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    monkeypatch.setattr(Partner, "url", property(lambda self: str(tmp_path / "origin")))
    config = Config.parse(
        {"partners": {"mol": "MolCrafts/mol@dev"}, "check": {"t": {"run": "true"}}}, Path("ci.toml")
    )
    (tmp_path / "repo").mkdir()
    logs: list[str] = []
    Workspace(tmp_path / "repo", config, log=logs.append).fetch()
    Workspace(tmp_path / "repo", config, log=logs.append).fetch()
    assert (tmp_path / "mol/.git").exists()
    assert logs[0].startswith("mol: cloning") and logs[1].startswith("mol: ../mol is detached @ ")
    assert not list(tmp_path.glob(".mol.*"))
