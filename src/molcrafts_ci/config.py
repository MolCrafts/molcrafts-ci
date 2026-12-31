"""`.github/ci.toml`: what a repository checks, in one human-readable file.

    [env]                                  # optional, set for every check
    PYTHONWARNDEFAULTENCODING = "1"

    [tools]                                # optional defaults for every check
    python = "3.12"                        # or a list: the first runs on every OS
    node = "site/.nvmrc"                   # a version, or a path to an .nvmrc
    rust = true                            # rust-toolchain.toml of this repo and partners
    go = "go.mod"                          # a version, or a path to a go.mod
    pnpm = "package.json"                  # the one whose packageManager names it
    wasm = true                            # wasm-pack and wasm-opt; Linux only

    [partners]                             # optional; without it dependencies
    molrs = "MolCrafts/molrs@v0.20.0"      # resolve normally (PyPI, crates.io)

    [check.test]
    run = "uv run pytest"                  # a command, or a list of commands
    paths = ["src/*", "tests/*"]           # `molci push` skips it unless one of these
                                           # changed (`*` also crosses folders; default:
                                           # any), or a file that no check names
    github-only = "needs Docker"           # why this machine cannot run it; rare
    setup = "scripts/ci-setup.sh"          # GitHub only, before `run`; gets no [env]
    timeout = 30                           # minutes; longer is a failure
    cache = ["build/ccache"]               # GitHub only: kept from run to run
    os = ["linux", "macos"]                # on GitHub; default: linux
    junit = ".ci-out/junit.xml"            # optional: summarised in the run
    cargo-test = ".ci-out/cargo-test.log"  # optional, instead of junit
    coverage = ".ci-out/coverage.json"     # optional: coverage.py JSON or LCOV
    dashboard = "tests"                    # optional: publish the counts as this
                                           # record (and coverage as `coverage`)

    [dashboard]                            # where `dashboard` checks publish
    project = "molpy"                      # every push to master is history

    [nightly]                              # optional: `molci nightly`
    package = "molcrafts-molpy-nightly"
    pyproject = "pyproject.toml"           # the package's pyproject (default)
    version-file = "src/molpy/version.py"  # where the release version is
    rename = { "molcrafts-molrs" = "molcrafts-molrs-nightly" }

GitHub installs the tools; a `setup` script only builds with them.

Every key is checked; a typo is an error that names the file and the key.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
from pathlib import Path
from typing import Any

CONFIG_PATH = Path(".github") / "ci.toml"
OSES = {"linux": "ubuntu-latest", "macos": "macos-latest"}
# A repository names its workflow `test`; molcrafts-ci runs the shared `ci` itself.
TEST_WORKFLOWS = ("test", "ci")
NAME = re.compile(r"[a-z0-9][a-z0-9-]*")
PARTNER = re.compile(r"(?P<repository>[\w.-]+/[\w.-]+)@(?P<ref>[\w./-]+)")


class ConfigError(ValueError):
    """`.github/ci.toml` is missing or says something this version cannot read."""


@dataclass(frozen=True)
class Partner:
    """A repository checked out next to this one, as `../<name>`, at a branch, tag or commit."""

    name: str
    repository: str
    ref: str

    @property
    def url(self) -> str:
        return f"https://github.com/{self.repository}.git"


@dataclass(frozen=True)
class Check:
    name: str
    run: tuple[str, ...]
    paths: tuple[str, ...] = ()
    github_only: str | None = None
    setup: str | None = None
    timeout: int = 30
    cache: tuple[str, ...] = ()
    os: tuple[str, ...] = ("linux",)
    python: tuple[str, ...] = ()
    node: str | None = None
    rust: bool = False
    go: str | None = None
    pnpm: str | None = None
    wasm: bool = False
    junit: str | None = None
    cargo_test: str | None = None
    coverage: str | None = None
    dashboard: str | None = None

    @property
    def pythons(self) -> tuple[str, ...]:
        """The Pythons to run it with, one after the other; "" is whichever there is."""
        return self.python or ("",)

    def names(self, file: str) -> bool:
        """Whether FILE is one of `paths`."""
        return any(fnmatchcase(file, pattern) for pattern in self.paths)


@dataclass(frozen=True)
class Dashboard:
    project: str


@dataclass(frozen=True)
class Nightly:
    package: str
    pyproject: str = "pyproject.toml"
    version_file: str | None = None
    rename: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Config:
    path: Path
    env: dict[str, str] = field(default_factory=dict)
    partners: tuple[Partner, ...] = ()
    checks: tuple[Check, ...] = ()
    dashboard: Dashboard | None = None
    nightly: Nightly | None = None

    @classmethod
    def load(cls, root: Path) -> Config:
        """Read `<root>/.github/ci.toml`."""
        path = root / CONFIG_PATH
        if not path.is_file():
            raise ConfigError(f"{path} does not exist; it lists what this repository checks")
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"{path}: {exc}") from exc
        return cls.parse(data, path)

    @classmethod
    def parse(cls, data: dict[str, Any], path: Path) -> Config:
        return _Reader(path).config(data)

    def select(self, names: Sequence[str] = ()) -> list[Check]:
        """The named checks, or all of them in file order."""
        return [self.check(name) for name in names] if names else list(self.checks)

    def affected_by(self, files: Sequence[str] | None) -> list[Check]:
        """The checks a change of FILES (None: unknown) can break.

        A file that no check names may matter to any of them, so then all run.
        """
        known = files is not None and all(any(c.names(f) for c in self.checks) for f in files)
        if not known:
            return list(self.checks)
        return [c for c in self.checks if not c.paths or any(map(c.names, files))]

    def check(self, name: str) -> Check:
        for check in self.checks:
            if check.name == name:
                return check
        have = ", ".join(c.name for c in self.checks) or "none"
        raise ConfigError(f"{self.path}: no [check.{name}] (have: {have})")


class _Reader:
    """Typed access to the parsed TOML, with errors that name the key."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def config(self, data: dict[str, Any]) -> Config:
        self.keys(data, "", {"env", "tools", "partners", "check", "dashboard", "nightly"})
        env = self.strings(data.get("env", {}), "env")
        tools = self.tools(data.get("tools", {}))
        partners = [self.partner(*item) for item in self.table(data, "partners").items()]
        checks = tuple(self.check(*item, tools) for item in self.table(data, "check").items())
        checks = tuple(c for c in checks if c.os)  # TRANSITION: a check for Windows only
        if not checks:
            raise ConfigError(f"{self.path}: no [check.<name>] table; list at least one check")
        return Config(
            path=self.path,
            env=env,
            partners=tuple(partners),
            checks=checks,
            dashboard=self.dashboard(data.get("dashboard"), checks),
            nightly=self.nightly(data.get("nightly")),
        )

    def fail(self, key: str, message: str) -> ConfigError:
        return ConfigError(f"{self.path}: {key}: {message}")

    def keys(self, value: Any, where: str, allowed: set[str]) -> None:
        if not isinstance(value, dict):
            raise self.fail(where, "must be a table")
        unknown = sorted(set(value) - allowed)
        if unknown:
            prefix = f"{where}." if where else ""
            raise self.fail(
                prefix + unknown[0],
                f"unknown key (allowed: {', '.join(sorted(allowed))}). "
                "Correct? Then this molci is old: `uv tool upgrade molcrafts-ci`",
            )

    def table(self, data: dict[str, Any], key: str) -> dict[str, Any]:
        value = data.get(key, {})
        if not isinstance(value, dict):
            raise self.fail(key, "must be a table")
        return value

    def strings(self, value: Any, key: str) -> dict[str, str]:
        if not isinstance(value, dict) or not all(isinstance(v, str) for v in value.values()):
            raise self.fail(key, 'must be a table of strings, e.g. NAME = "value"')
        return dict(value)

    def optional_str(self, value: Any, key: str) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not value:
            raise self.fail(key, "must be a non-empty string")
        return value

    def boolean(self, value: Any, key: str) -> bool:
        if not isinstance(value, bool):
            raise self.fail(key, "must be true or false")
        return value

    def versions(self, value: Any, key: str) -> tuple[str, ...]:
        if value is None:
            return ()
        items = [value] if isinstance(value, str) else value
        if not isinstance(items, list) or not items or not all(isinstance(v, str) for v in items):
            raise self.fail(key, 'must be a version or a list of versions, e.g. "3.12"')
        return tuple(items)

    def paths(self, value: Any, key: str) -> tuple[str, ...]:
        if not isinstance(value, list) or not all(isinstance(p, str) and p for p in value):
            raise self.fail(key, 'must be a list of paths, e.g. ["src/*"]')
        return tuple(value)

    def partner(self, name: str, spec: Any) -> Partner:
        key = f"partners.{name}"
        if not NAME.fullmatch(name):
            raise self.fail(key, "a partner name is lower case, digits and dashes")
        match = PARTNER.fullmatch(spec) if isinstance(spec, str) else None
        if not match:
            raise self.fail(key, 'must read "<owner>/<repository>@<branch, tag or commit>"')
        return Partner(name=name, repository=match["repository"], ref=match["ref"])

    def tools(self, spec: Any) -> dict[str, Any]:
        """What [tools] says for every check that does not say it itself."""
        self.keys(spec, "tools", {"python", "node", "rust", "go", "pnpm", "wasm"})
        return {
            "python": self.versions(spec.get("python"), "tools.python"),
            "node": self.optional_str(spec.get("node"), "tools.node"),
            "rust": self.boolean(spec.get("rust", False), "tools.rust"),
            "go": self.optional_str(spec.get("go"), "tools.go"),
            "pnpm": self.optional_str(spec.get("pnpm"), "tools.pnpm"),
            "wasm": self.boolean(spec.get("wasm", False), "tools.wasm"),
        }

    def check(self, name: str, spec: Any, tools: dict[str, Any]) -> Check:
        key = f"check.{name}"
        if not NAME.fullmatch(name):
            raise self.fail(key, "a check name is lower case, digits and dashes")
        # TRANSITION: until no repository says `stage` or `windows`.
        spec = {name: value for name, value in spec.items() if name != "stage"}
        if "windows" in spec.get("os", ()):
            spec = spec | {"os": [name for name in spec["os"] if name != "windows"]}
        self.keys(
            spec,
            key,
            {
                "run",
                "github-only",
                "os",
                "python",
                "node",
                "rust",
                "junit",
                "cargo-test",
                "coverage",
            }
            | {"dashboard", "paths", "setup", "timeout", "cache", "go", "pnpm", "wasm"},
        )
        timeout = spec.get("timeout", 30)
        if type(timeout) is not int or timeout < 1:
            raise self.fail(f"{key}.timeout", "must be a number of minutes")
        oses = self.oses(spec.get("os", ["linux"]), f"{key}.os")
        wasm = self.boolean(spec.get("wasm", tools["wasm"]), f"{key}.wasm")
        if wasm and oses != ("linux",):
            raise self.fail(f"{key}.wasm", "is for Linux only")
        return Check(
            name=name,
            run=self.commands(spec.get("run"), f"{key}.run"),
            paths=self.paths(spec.get("paths", []), f"{key}.paths"),
            github_only=self.optional_str(spec.get("github-only"), f"{key}.github-only"),
            setup=self.optional_str(spec.get("setup"), f"{key}.setup"),
            timeout=timeout,
            cache=self.paths(spec.get("cache", []), f"{key}.cache"),
            os=oses,
            python=self.versions(spec.get("python"), f"{key}.python") or tools["python"],
            node=self.optional_str(spec.get("node"), f"{key}.node") or tools["node"],
            rust=self.boolean(spec.get("rust", tools["rust"]), f"{key}.rust"),
            go=self.optional_str(spec.get("go"), f"{key}.go") or tools["go"],
            pnpm=self.optional_str(spec.get("pnpm"), f"{key}.pnpm") or tools["pnpm"],
            wasm=wasm,
            **self.measured(spec, key),
        )

    def commands(self, value: Any, key: str) -> tuple[str, ...]:
        items = [value] if isinstance(value, str) else value
        if (
            not isinstance(items, list)
            or not items
            or not all(isinstance(c, str) and c.strip() for c in items)
        ):
            raise self.fail(key, "must be a command or a list of commands")
        return tuple(items)

    def oses(self, value: Any, key: str) -> tuple[str, ...]:
        items = [value] if isinstance(value, str) else value
        if not isinstance(items, list) or any(o not in OSES for o in items):  # TRANSITION: empty
            raise self.fail(key, f"must list some of {', '.join(OSES)}")
        return tuple(dict.fromkeys(items))

    def measured(self, spec: dict[str, Any], key: str) -> dict[str, str | None]:
        """The files a check leaves, and the record they are published as."""
        names = ("junit", "cargo-test", "coverage", "dashboard")
        junit, cargo_test, coverage, dashboard = (
            self.optional_str(spec.get(name), f"{key}.{name}") for name in names
        )
        if junit and cargo_test:
            raise self.fail(key, "name `junit` or `cargo-test`, not both")
        if dashboard and not (junit or cargo_test or coverage):
            raise self.fail(f"{key}.dashboard", "needs `junit`, `cargo-test` or `coverage`")
        return {
            "junit": junit,
            "cargo_test": cargo_test,
            "coverage": coverage,
            "dashboard": dashboard,
        }

    def dashboard(self, spec: Any, checks: tuple[Check, ...]) -> Dashboard | None:
        publishers = [c for c in checks if c.dashboard]
        if spec is None:
            if publishers:
                raise self.fail(f"check.{publishers[0].name}.dashboard", "needs a [dashboard]")
            return None
        self.keys(spec, "dashboard", {"project"})
        project = self.optional_str(spec.get("project"), "dashboard.project")
        if project is None:
            raise self.fail("dashboard.project", "is required")
        if not publishers:
            raise self.fail("dashboard", 'no check publishes; give one `dashboard = "tests"`')
        records = [c.dashboard for c in publishers if c.junit or c.cargo_test]
        records += ["coverage" for c in publishers if c.coverage]
        repeated = sorted({r for r in records if records.count(r) > 1})
        if repeated:
            raise self.fail("dashboard", f"two checks publish the record {repeated[0]!r}")
        return Dashboard(project=project)

    def nightly(self, spec: Any) -> Nightly | None:
        if spec is None:
            return None
        self.keys(spec, "nightly", {"package", "pyproject", "version-file", "rename"})
        package = self.optional_str(spec.get("package"), "nightly.package")
        if package is None:
            raise self.fail("nightly.package", "is required")
        return Nightly(
            package=package,
            pyproject=self.optional_str(spec.get("pyproject"), "nightly.pyproject")
            or "pyproject.toml",
            version_file=self.optional_str(spec.get("version-file"), "nightly.version-file"),
            rename=self.strings(spec.get("rename", {}), "nightly.rename"),
        )
