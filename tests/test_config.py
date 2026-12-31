from __future__ import annotations

import re
from pathlib import Path

import pytest

from molcrafts_ci.config import Config, ConfigError

MOLPY = """
[env]
PYTHONWARNDEFAULTENCODING = "1"

[tools]
python = "3.12"
rust = true

[partners]
molrs = "MolCrafts/molrs@dev"

[check.lint]
github-only = "no reason"
run = ["uvx ruff check src", "uvx ty check src"]

[check.test]
run = "uv run pytest"
os = ["linux", "macos"]
python = ["3.12", "3.14"]
junit = ".ci-out/junit.xml"
coverage = ".ci-out/coverage.json"
dashboard = "tests"

[dashboard]
project = "molpy"
"""


def write(tmp_path: Path, text: str) -> Path:
    (tmp_path / ".github").mkdir(exist_ok=True)
    (tmp_path / ".github/ci.toml").write_text(text, encoding="utf-8")
    return tmp_path


def test_reads_every_table(tmp_path: Path) -> None:
    config = Config.load(write(tmp_path, MOLPY))
    assert config.env == {"PYTHONWARNDEFAULTENCODING": "1"}
    assert [(p.name, p.repository, p.ref) for p in config.partners] == [
        ("molrs", "MolCrafts/molrs", "dev")
    ]
    lint, test = config.checks
    assert lint.run == ("uvx ruff check src", "uvx ty check src")
    assert (lint.github_only, test.github_only) == ("no reason", None)
    assert lint.os == ("linux",)
    # [tools] fills in what a check does not say.
    assert lint.python == ("3.12",) and lint.rust is True
    assert test.python == ("3.12", "3.14")
    assert config.dashboard.project == "molpy"


def test_partners_are_optional(tmp_path: Path) -> None:
    config = Config.load(write(tmp_path, '[check.test]\nrun = "pytest"\n'))
    assert config.partners == ()


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ('[check.test]\nrun = "x"\nstgae = "pre-push"\n', "check.test.stgae: unknown key"),
        ("[check.test]\nrun = []\n", "check.test.run: must be a command"),
        ('[check.test]\nrun = "x"\nos = ["ubuntu"]\n', "check.test.os: must list"),
        ('[check.test]\nrun = "x"\nos = ["linux", "windows"]\n', "check.test.os: must list"),
        ('[check.test]\nrun = "x"\nos = []\n', "check.test.os: must list"),
        ('[check.test]\nrun = "x"\nstage = "master"\n', "check.test.stage: unknown key"),
        ('[partners]\nmolrs = "molrs"\n[check.t]\nrun = "x"\n', "partners.molrs: must read"),
        ('[partners]\nmolrs = "MolCrafts/molrs@0123abc"\n', "ci.toml: no [check.<name>]"),
        ('[check.t]\nrun = "x"\n[dashboard]\nproject = "p"\n', "dashboard: no check publishes"),
        ('[check.t]\nrun = "x"\ndashboard = "tests"\n', "check.t.dashboard: needs `junit`"),
        (
            '[check.t]\nrun = "x"\njunit = "j"\ncargo-test = "c"\n',
            "check.t: name `junit` or `cargo-test`, not both",
        ),
        (
            '[check.a]\nrun = "x"\njunit = "j"\ndashboard = "tests"\n'
            '[check.b]\nrun = "x"\ncargo-test = "c"\ndashboard = "tests"\n'
            '[dashboard]\nproject = "p"\n',
            "dashboard: two checks publish the record 'tests'",
        ),
        ('[check.Test]\nrun = "x"\n', "check.Test: a check name is lower case"),
        ('[tools]\ngo = 1.26\n[check.t]\nrun = "x"\n', "tools.go: must be a non-empty string"),
        ('[check.t]\nrun = "x"\nwasm = "yes"\n', "check.t.wasm: must be true or false"),
        (
            '[check.t]\nrun = "x"\nwasm = true\nos = ["linux", "macos"]\n',
            "check.t.wasm: is for Linux only",
        ),
    ],
)
def test_mistakes_name_the_key(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ConfigError, match=re.escape(message)):
        Config.load(write(tmp_path, text))


def test_missing_file_says_what_it_is_for(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="lists what this repository checks"):
        Config.load(tmp_path)
