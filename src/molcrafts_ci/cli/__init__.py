"""`molci`: run a repository's checks, and build, validate and ingest snapshots.

`validate-snapshot`, `ingest` and `snapshot` print one JSON object per line, for
actions/submit. The others talk to a person.
"""

from __future__ import annotations

import argparse

from molcrafts_ci.cli.base import Command
from molcrafts_ci.cli.checks import (
    CheckCommand,
    PartnersCommand,
    PlanCommand,
    PushCommand,
    RustCommand,
)
from molcrafts_ci.cli.packages import NightlyCommand, ReleaseReadyCommand
from molcrafts_ci.cli.roadmap import RoadmapCommand
from molcrafts_ci.cli.snapshots import (
    IngestCommand,
    ReportCommand,
    SnapshotCommand,
    ValidateCommand,
)

COMMANDS: tuple[Command, ...] = (
    PushCommand(),
    RoadmapCommand(),
    CheckCommand(),
    PlanCommand(),
    PartnersCommand(),
    RustCommand(),
    ReleaseReadyCommand(),
    NightlyCommand(),
    ValidateCommand(),
    IngestCommand(),
    SnapshotCommand(),
    ReportCommand(),
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="molci")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in COMMANDS:
        subparser = subparsers.add_parser(command.name, help=command.help)
        command.arguments(subparser)
        subparser.set_defaults(command=command)
    args = parser.parse_args(argv)
    try:
        return args.command.run(args)
    except Exception as exc:  # noqa: BLE001 — CLI boundary
        args.command.fail(exc)
        return 2
