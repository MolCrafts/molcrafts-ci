"""What every `molci` subcommand is."""

from __future__ import annotations

import json
import sys
from abc import ABC, abstractmethod
from argparse import ArgumentParser, Namespace
from pathlib import Path
from typing import Any, ClassVar

from molcrafts_ci.results import Coverage


def optional_path(text: str) -> Path | None:
    """An option a workflow passes empty is one it does not pass."""
    return Path(text) if text else None


class Command(ABC):
    """One subcommand: its arguments, what it does, and how it tells an error."""

    name: ClassVar[str]
    help: ClassVar[str]

    @abstractmethod
    def arguments(self, parser: ArgumentParser) -> None: ...

    @abstractmethod
    def run(self, args: Namespace) -> int:
        """Do it; the exit code."""

    def fail(self, error: Exception) -> None:
        print(f"molci {self.name}: {error}", file=sys.stderr)

    @staticmethod
    def root(parser: ArgumentParser) -> None:
        parser.add_argument(
            "--root", type=Path, default=Path(), help="Repository root (default: .)"
        )

    @staticmethod
    def coverage(parser: ArgumentParser) -> None:
        parser.add_argument(
            "--coverage", type=optional_path, help="Coverage report; see --coverage-format"
        )
        parser.add_argument(
            "--coverage-format",
            choices=Coverage.FORMATS,
            default="auto",
            help="coverage.py JSON or an LCOV tracefile (default: LCOV for .info/.lcov)",
        )


class JsonCommand(Command):
    """A subcommand for actions/submit: one JSON object per line."""

    @staticmethod
    def emit(record: dict[str, Any]) -> None:
        print(json.dumps(record))

    def fail(self, error: Exception, **about: str) -> None:
        print(json.dumps({"ok": False, **about, "error": str(error)}), file=sys.stderr)


class SnapshotFilesCommand(JsonCommand):
    """A subcommand that treats each of several snapshot files alike."""

    def arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument("path", nargs="+", type=Path, help="Path to Snapshot JSON")

    @abstractmethod
    def handle(self, path: Path, args: Namespace) -> dict[str, Any]:
        """What to say about one file; an error when it is broken."""

    def run(self, args: Namespace) -> int:
        """Report all failures rather than the first.

        A CI run that produced four snapshots should say which of them is broken in
        one go; stopping at the first sends the operator round the loop four times.
        """
        failed = False
        for path in args.path:
            try:
                self.emit(self.handle(path, args))
            except Exception as exc:  # noqa: BLE001 — CLI boundary
                failed = True
                self.fail(exc, path=str(path))
        return 2 if failed else 0
