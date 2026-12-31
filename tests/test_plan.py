from __future__ import annotations

import re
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
            "lint": {"run": "ruff check"},
            "test": {
                "run": "pytest",
                "os": ["linux", "macos"],
                "python": ["3.12", "3.14"],
                "junit": "junit.xml",
                "dashboard": "tests",
                "setup": "scripts/setup.sh",
                "timeout": 45,
                "cache": ["build/ccache", "build/x"],
            },
            "conformance": {"run": "pytest", "junit": "c.xml", "dashboard": "conformance"},
            "site": {"run": "npm test", "node": "site/.nvmrc", "paths": ["site/*"]},
            "server": {"run": "go test ./...", "go": "../molq/go.mod"},
            "wasm": {"run": "wasm-pack test", "go": "1.26", "wasm": True},
            "ui": {"run": "pnpm test", "pnpm": "../ui/package.json"},
        },
        "dashboard": {"project": "molpy"},
    },
    Path("ci.toml"),
)
MASTER = Event(name="push", ref="refs/heads/master")
TAG = Event(name="push", ref="refs/tags/v1.0.0")
LINUX = [
    "lint",
    "test (linux, 3.12)",
    "test (linux, 3.14)",
    "conformance",
    "site",
    "server",
    "wasm",
    "ui",
]


def legs(config: Config, event: Event) -> list[dict]:
    return [leg.row() for leg in Plan(config, event).legs()]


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
        "test (linux, 3.14)",
        "conformance",
        "site",
        "server",
        "wasm",
        "ui",
    ]
    assert rows[2]["runs-on"] == "macos-latest"
    assert (rows[1]["setup"], rows[1]["timeout"]) == ("scripts/setup.sh", 45)
    assert (rows[0]["setup"], rows[0]["timeout"]) == ("", 30)
    assert (rows[0]["cache"], rows[1]["cache"]) == ("", "build/ccache\nbuild/x")


@pytest.mark.parametrize("name", ["pull_request", "workflow_dispatch"])
def test_every_other_run_is_every_check_on_linux(name: str) -> None:
    assert names(legs(CONFIG, Event(name, "refs/pull/1/merge"))) == LINUX


def test_the_workflow_does_not_skip_a_pull_request_into_master() -> None:
    path = Path(__file__).parent.parent / ".github/workflows/ci.yml"
    condition = yaml.safe_load(path.read_text("utf-8"))["jobs"]["plan"]["if"]
    assert "github.base_ref == 'master' ||" in condition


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


def test_every_check_gets_the_partners() -> None:
    assert all(r["partners"] for r in legs(CONFIG, TAG))


def test_node_version_file_and_lockfile() -> None:
    site = next(r for r in legs(CONFIG, MASTER) if r["check"] == "site")
    assert site["node-version-file"] == "site/.nvmrc"
    assert site["node-version"] == ""
    assert site["node-lockfile"] == "site/package-lock.json"


def test_go_is_a_version_or_a_go_mod_and_wasm_is_a_switch() -> None:
    rows = {r["check"]: r for r in legs(CONFIG, MASTER)}
    tools = {
        name: (rows[name]["go-version"], rows[name]["go-version-file"], rows[name]["wasm"])
        for name in ("server", "wasm", "site")
    }
    assert tools == {
        "server": ("", "../molq/go.mod", False),
        "wasm": ("1.26", "", True),
        "site": ("", "", False),
    }


def test_pnpm_is_the_file_that_names_its_version() -> None:
    rows = {r["check"]: r["pnpm"] for r in legs(CONFIG, MASTER)}
    assert (rows["ui"], rows["site"]) == ("../ui/package.json", "")


def test_the_workflow_reads_only_what_the_plan_writes() -> None:
    text = (Path(__file__).parent.parent / ".github/workflows/ci.yml").read_text("utf-8")
    assert set(re.findall(r"matrix\.([a-z-]+)", text)) <= set(legs(CONFIG, MASTER)[0])


def test_the_workflow_installs_go_and_wasm_before_the_setup_script() -> None:
    path = Path(__file__).parent.parent / ".github/workflows/ci.yml"
    steps = yaml.safe_load(path.read_text("utf-8"))["jobs"]["check"]["steps"]
    uses = [step.get("uses", step.get("name", "")).split("@")[0] for step in steps]
    order = ["$/actions/setup-wasm", "actions/setup-node", "actions/setup-go", "Setup"]
    # setup-wasm brings a Node of its own; the one of the check comes after it.
    assert [u for u in uses if u in order] == order


def test_setup_wasm_needs_no_npm_lockfile() -> None:
    path = Path(__file__).parent.parent / "actions/setup-wasm/action.yml"
    node = yaml.safe_load(path.read_text("utf-8"))["runs"]["steps"][0]
    assert node["with"]["package-manager-cache"] == "false"
