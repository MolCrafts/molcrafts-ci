"""The subcommands that run checks, and those that prepare a CI job for them."""

from __future__ import annotations

import json
import sys
from argparse import ArgumentParser, Namespace

from molcrafts_ci.cli.base import Command
from molcrafts_ci.config import Config
from molcrafts_ci.hooks import require_hooks
from molcrafts_ci.log import stderr
from molcrafts_ci.plan import Event, Plan
from molcrafts_ci.push import PrePush
from molcrafts_ci.run import Runner
from molcrafts_ci.workspace import Workspace


class PushCommand(Command):
    name = "push"
    help = "Pre-push hook: every check the pushed files can break"

    def arguments(self, parser: ArgumentParser) -> None:
        self.root(parser)

    def run(self, args: Namespace) -> int:
        return PrePush(args.root, Config.load(args.root)).run()


class CheckCommand(Command):
    name = "check"
    help = "Run checks from .github/ci.toml"

    def arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("name", nargs="*", help="Checks to run (default: all)")
        parser.add_argument("--python", help="Python for uv (default: each the check declares)")
        self.root(parser)

    def run(self, args: Namespace) -> int:
        config = Config.load(args.root)
        return Runner(args.root, config).run(config.select(args.name), python=args.python)


class PlanCommand(Command):
    name = "plan"
    help = "CI: the jobs of this run, as a GitHub output line"

    def arguments(self, parser: ArgumentParser) -> None:
        self.root(parser)

    def run(self, args: Namespace) -> int:
        config = Config.load(args.root)
        require_hooks(args.root, config)
        rows = [leg.row() for leg in Plan(config, Event.from_environment()).legs()]
        # macOS jobs start only after the Linux ones passed.
        linux = [row for row in rows if row["runs-on"].startswith("ubuntu")]
        print(f"checks={json.dumps(linux)}")
        print(f"ports={json.dumps([row for row in rows if row not in linux])}")
        for row in rows:
            print(f"  {row['name']} on {row['runs-on']}", file=sys.stderr)
        return 0


class PartnersCommand(Command):
    name = "partners"
    help = "Clone missing [partners] next to this repository"

    def arguments(self, parser: ArgumentParser) -> None:
        self.root(parser)

    def run(self, args: Namespace) -> int:
        config = Config.load(args.root)
        if not config.partners:
            stderr("no [partners] in .github/ci.toml; dependencies resolve normally")
        Workspace(args.root, config).fetch()
        return 0


class RustCommand(Command):
    name = "rust"
    help = "CI: install pinned Rust toolchains, list cargo workspaces"

    def arguments(self, parser: ArgumentParser) -> None:
        self.root(parser)

    def run(self, args: Namespace) -> int:
        workspaces = Workspace(args.root, Config.load(args.root)).rust_toolchains()
        print("workspaces<<EOF")
        print("\n".join(workspaces))
        print("EOF")
        return 0
