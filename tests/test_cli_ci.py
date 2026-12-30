"""The subcommands the workflows call, from their arguments to what they print."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from molcrafts_ci.cli import main

CONFIG = """[check.test]
run = "true"
os = ["linux", "macos"]
[check.published]
stage = "release"
run = "true"
[nightly]
package = "mol-nightly"
"""


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / ".github").mkdir()
    (tmp_path / ".github/ci.toml").write_text(CONFIG, encoding="utf-8")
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
    assert names == {"checks": ["test (linux)"], "ports": ["test (macos)"]}


def test_plan_reads_the_branch_a_pull_request_goes_into(repo, monkeypatch, capsys) -> None:
    (repo / ".github/ci.toml").write_text('[check.lint]\nstage = "master"\nrun = "true"\n')
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    for base, planned in (("dev", 0), ("master", 1)):
        monkeypatch.setenv("GITHUB_BASE_REF", base)
        assert main(["plan", "--root", str(repo)]) == 0
        checks = capsys.readouterr().out.splitlines()[0].removeprefix("checks=")
        assert len(json.loads(checks)) == planned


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
