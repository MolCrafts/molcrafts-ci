from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from molcrafts_ci.config import Config, ConfigError, Partner
from molcrafts_ci.run import Runner
from molcrafts_ci.workspace import Workspace

CONFIG = Config.parse(
    {
        "env": {"GREETING": "hello"},
        "check": {
            "lint": {"run": "echo lint >> log"},
            "test": {
                "run": ['echo "$GREETING $UV_PYTHON" >> log', "false | cat", "echo never >> log"]
            },
        },
    },
    Path("ci.toml"),
)


def test_select_by_name_or_everything() -> None:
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


def test_check_runs_every_python_or_the_one_asked_for(tmp_path: Path) -> None:
    config = Config.parse(
        {"check": {"t": {"run": "echo $UV_PYTHON >> version", "python": ["3.12", "3.14"]}}},
        Path("ci.toml"),
    )
    assert Runner(tmp_path, config).run(config.checks) == 0
    assert Runner(tmp_path, config).run(config.checks, python="3.14") == 0
    assert (tmp_path / "version").read_text().split() == ["3.12", "3.14", "3.14"]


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
