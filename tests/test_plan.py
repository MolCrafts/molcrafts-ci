from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from molcrafts_ci.config import Config
from molcrafts_ci.plan import Event, Plan

CONFIG = Config.parse(
    {
        "tools": {"python": "3.12"},
        "partners": {"molrs": "MolCrafts/molrs@dev"},
        "check": {
            "lint": {"run": "ruff check", "stage": "master"},
            "test": {
                "run": "pytest",
                "os": ["linux", "macos", "windows"],
                "python": ["3.12", "3.14"],
                "junit": "junit.xml",
                "dashboard": "tests",
                "setup": "scripts/setup.sh",
                "timeout": 45,
                "cache": ["build/ccache", "build/x"],
            },
            "conformance": {"run": "pytest", "junit": "c.xml", "dashboard": "conformance"},
            "site": {"run": "npm test", "node": "site/.nvmrc", "paths": ["site/*"]},
            "published": {"run": "pytest --no-sources", "stage": "release"},
        },
        "dashboard": {"project": "molpy"},
    },
    Path("ci.toml"),
)
MASTER = Event(name="push", ref="refs/heads/master")
TAG = Event(name="push", ref="refs/tags/v1.0.0")
LINUX = ["test (linux, 3.12)", "test (linux, 3.14)", "conformance", "site"]


def legs(config: Config, event: Event, *, release: bool = False) -> list[dict]:
    return [leg.row() for leg in Plan(config, event, release=release).legs()]


def names(rows: list[dict]) -> list[str]:
    return [r["name"] for r in rows]


@pytest.mark.parametrize("event", [MASTER, TAG])
def test_master_and_tags_run_every_leg(event: Event) -> None:
    rows = legs(CONFIG, event)
    # Each OS runs the first Python; the second Python runs on linux only.
    assert names(rows) == [
        "lint",
        "test (linux, 3.12)",
        "test (macos, 3.12)",
        "test (windows, 3.12)",
        "test (linux, 3.14)",
        "conformance",
        "site",
    ]
    assert rows[2]["runs-on"] == "macos-latest"
    assert (rows[1]["setup"], rows[1]["timeout"]) == ("scripts/setup.sh", 45)
    assert (rows[0]["setup"], rows[0]["timeout"]) == ("", 30)
    assert (rows[0]["cache"], rows[1]["cache"]) == ("", "build/ccache\nbuild/x")


def test_a_pull_request_gets_the_push_checks_on_linux() -> None:
    assert names(legs(CONFIG, Event("pull_request", "refs/pull/1/merge"))) == LINUX


def test_a_pull_request_into_master_gets_every_check_on_linux() -> None:
    event = Event("pull_request", "refs/pull/1/merge", base="master")
    assert names(legs(CONFIG, event)) == ["lint", *LINUX]


def test_the_workflow_does_not_skip_a_pull_request_into_master() -> None:
    path = Path(__file__).parent.parent / ".github/workflows/ci.yml"
    condition = yaml.safe_load(path.read_text("utf-8"))["jobs"]["plan"]["if"]
    assert "github.base_ref == 'master' ||" in condition


def test_a_manual_run_is_every_check_on_linux() -> None:
    assert names(legs(CONFIG, Event("workflow_dispatch", "refs/heads/dev"))) == ["lint", *LINUX]


def test_a_push_to_master_publishes_the_first_leg_of_each_record() -> None:
    def published(event: Event) -> list[tuple]:
        return [
            (r["name"], r["dashboard"], r["record"]) for r in legs(CONFIG, event) if r["dashboard"]
        ]

    assert published(MASTER) == [
        ("test (linux, 3.12)", "molpy", "tests"),
        ("conformance", "molpy", "conformance"),
    ]
    assert published(TAG) == []
    assert published(Event("workflow_dispatch", "refs/heads/master")) == []
    assert published(Event("push", "refs/heads/master", upstream=False)) == []


def test_release_checks_are_planned_apart_without_partners() -> None:
    rows = legs(CONFIG, TAG, release=True)
    assert names(rows) == ["published"]
    assert rows[0]["partners"] is False
    assert all(r["partners"] for r in legs(CONFIG, TAG))


def test_node_version_file_and_lockfile() -> None:
    site = next(r for r in legs(CONFIG, MASTER) if r["check"] == "site")
    assert site["node-version-file"] == "site/.nvmrc"
    assert site["node-version"] == ""
    assert site["node-lockfile"] == "site/package-lock.json"
