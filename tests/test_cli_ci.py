"""The subcommands the workflows call, from their arguments to what they print."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from molcrafts_ci.cli import main

HOOKS = """default_install_hook_types: [pre-commit, pre-push]
repos:
  - repo: local
    hooks:
      - {id: molci, entry: molci push, stages: [pre-push]}
"""
CONFIG = """[check.test]
run = "true"
os = ["linux", "macos"]
[check.lint]
run = "uvx pre-commit run --all-files"
[nightly]
package = "mol-nightly"
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github/ci.toml").write_text(CONFIG, encoding="utf-8")
    (tmp_path / ".pre-commit-config.yaml").write_text(HOOKS, encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "mol"\nversion = "1.2.0"\n', encoding="utf-8"
    )
    return tmp_path


def test_plan_prints_linux_apart_from_the_other_systems(repo, monkeypatch, capsys) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setenv("GITHUB_REF", "refs/heads/master")
    assert main(["plan", "--root", str(repo)]) == 0
    lines = dict(line.split("=", 1) for line in capsys.readouterr().out.splitlines())
    names = {key: [row["name"] for row in json.loads(rows)] for key, rows in lines.items()}
    assert names == {"checks": ["test (linux)", "lint"], "ports": ["test (macos)"]}


@pytest.mark.parametrize(
    ("file", "old", "new", "message"),
    [
        (".pre-commit-config.yaml", "molci push", "true", "no hook runs `molci push`"),
        (".pre-commit-config.yaml", "stages: [pre-push]", "x: y", "no hook runs `molci push`"),
        (".pre-commit-config.yaml", "[pre-commit, pre-push]", "[pre-push]", "needs pre-commit"),
        (".github/ci.toml", "--all-files", "", "no check runs `pre-commit run --all-files`"),
    ],
)
def test_plan_refuses_hooks_weaker_than_github(repo, capsys, file, old, new, message) -> None:
    (repo / file).write_text((repo / file).read_text("utf-8").replace(old, new), "utf-8")
    assert main(["plan", "--root", str(repo)]) == 2
    assert message in capsys.readouterr().err
    (repo / ".pre-commit-config.yaml").unlink()
    assert main(["plan", "--root", str(repo)]) == 2
    assert "is missing" in capsys.readouterr().err


def test_nightly_stamps_the_version_it_prints(repo, capsys) -> None:
    assert main(["nightly", "--print-version", "--root", str(repo)]) == 0
    assert capsys.readouterr().out.startswith("1.2.0.dev")
    assert main(["nightly", "--version", "1.2.0.dev7", "--root", str(repo)]) == 0
    assert capsys.readouterr().out == "1.2.0.dev7\n"
    assert 'name = "mol-nightly"\nversion = "1.2.0.dev7"' in (repo / "pyproject.toml").read_text()


@pytest.mark.parametrize("ref", ["refs/heads/dev", "refs/tags/v9"])
def test_release_ready_reads_the_version_of_a_file(repo, monkeypatch, capsys, ref) -> None:
    monkeypatch.setenv("GITHUB_REF", ref)
    argv = ["release-ready", "--version-file", str(repo / "pyproject.toml")]
    assert main(argv) == (0 if ref == "refs/heads/dev" else 2)
    error = capsys.readouterr().err
    assert "version 1.2.0" in error or "the version is 1.2.0" in error


def test_an_error_names_the_subcommand(tmp_path, capsys) -> None:
    for command in ("check", "push", "plan", "partners", "rust", "nightly"):
        assert main([command, "--root", str(tmp_path)]) == 2
        assert capsys.readouterr().err.startswith(f"molci {command}: ")
