"""The subcommands that build, check, store and summarise what a run measured."""

from __future__ import annotations

from argparse import ArgumentParser, Namespace
from pathlib import Path
from typing import Any

from molcrafts_ci.cli.base import Command, JsonCommand, SnapshotFilesCommand, optional_path
from molcrafts_ci.manifest import Manifest, Source, Tracking
from molcrafts_ci.producers import detect_profile, github_source
from molcrafts_ci.report import Report
from molcrafts_ci.results import Results
from molcrafts_ci.snapshot import Snapshot
from molcrafts_ci.store import SnapshotStore


class ValidateCommand(SnapshotFilesCommand):
    name = "validate-snapshot"
    help = "Validate one or more Snapshot JSON files"

    def handle(self, path: Path, args: Namespace) -> dict[str, Any]:
        snapshot = Snapshot.model_validate_json(path.read_text(encoding="utf-8"))
        manifest = snapshot.manifest
        return {
            "ok": True,
            "path": str(path),
            "snapshot_id": snapshot.snapshot_id(),
            "record": manifest.record,
            "profile": manifest.profile,
            # The submit action reads this to decide whether the run has
            # anything to push; without it the caller has to parse the
            # snapshot a second time in shell.
            "tracking": manifest.tracking.enabled,
            "generation": manifest.tracking.generation,
        }


class IngestCommand(SnapshotFilesCommand):
    name = "ingest"
    help = "Persist snapshot + append index (tracking must be on)"

    def arguments(self, parser: ArgumentParser) -> None:
        super().arguments(parser)
        parser.add_argument("--project", required=True)
        parser.add_argument("--data-root", type=Path, default=Path("data"))
        parser.add_argument(
            "--if-exists",
            choices=["fail", "skip"],
            default="fail",
            help="What to do when the snapshot is already stored (default: fail)",
        )
        parser.add_argument(
            "--skip-untracked",
            action="store_true",
            help="Report untracked snapshots instead of failing on them",
        )

    def handle(self, path: Path, args: Namespace) -> dict[str, Any]:
        store, snapshot = SnapshotStore(args.data_root), Snapshot.read(path)
        record, snapshot_id = snapshot.manifest.record, snapshot.snapshot_id()
        common = {"ok": True, "path": str(path), "snapshot_id": snapshot_id, "record": record}
        if args.skip_untracked and not snapshot.manifest.tracking.enabled:
            # Not an error: an untracked snapshot is a deliberate transient,
            # and its producer still wants the rest of the run to go green.
            return {**common, "status": "untracked"}
        # The index is the published history, so "already there" means indexed,
        # not merely a file on disk. A re-run changes the entry it replaces.
        before = store.index.get(args.project, record, snapshot_id)
        stored = store.ingest(args.project, snapshot, if_exists=args.if_exists)
        same = store.index.get(args.project, record, snapshot_id) == before
        return {**common, "status": "skipped" if same else "ingested", "stored": str(stored)}


class SnapshotCommand(JsonCommand):
    name = "snapshot"
    help = "Build tests/coverage Snapshots from a test run's native output"

    def arguments(self, parser: ArgumentParser) -> None:
        add = parser.add_argument
        add("--out", type=Path, required=True, help="Directory to write the snapshots into")
        add("--junit", type=optional_path, help="JUnit XML from pytest --junitxml")
        add(
            "--cargo-test",
            type=optional_path,
            help="Log from cargo test, the run whose 'test result:' lines are the totals",
        )
        self.coverage(parser)
        add(
            "--tests-producer",
            help="Producer name stored on the tests snapshot (default: pytest or cargo-test)",
        )
        add(
            "--tests-record",
            default="tests",
            help="Record name of the tests snapshot (default: tests), e.g. conformance",
        )
        add("--coverage-producer", default="coverage.py")
        add("--profile", help="Override the detected <os>-<arch> profile")
        add(
            "--source-root",
            type=Path,
            default=Path(),
            help="Strip this prefix from coverage file paths (default: the working "
            "directory), so a snapshot records repo paths and not the runner's layout",
        )
        add("--generation", type=int, default=1)
        add(
            "--track",
            action="store_true",
            help="Mark the snapshots as project history. Only a push to the default "
            "branch should do this; a pull request must not.",
        )

    def run(self, args: Namespace) -> int:
        results = Results.of(
            junit=args.junit,
            cargo_test=args.cargo_test,
            coverage=args.coverage,
            coverage_format=args.coverage_format,
            source_root=args.source_root.resolve(),
        )
        if not (results.tests or results.coverage):
            raise ValueError("nothing to build: pass --junit, --cargo-test, and/or --coverage")
        source = github_source(require_commit=args.track)
        args.out.mkdir(parents=True, exist_ok=True)
        if tests := results.tests:
            producer = args.tests_producer or tests.producer
            self._write(args, source, args.tests_record, producer, tests.payload())
        if results.coverage:
            payload = results.coverage.payload()
            self._write(args, source, "coverage", args.coverage_producer, payload)
        return 0

    def _write(
        self, args: Namespace, source: Source, record: str, producer: str, payload: dict[str, Any]
    ) -> None:
        manifest = Manifest(
            record=record,
            source=source,
            producer=producer,
            profile=args.profile or detect_profile(),
            tracking=Tracking(enabled=args.track, generation=args.generation),
        )
        snapshot = Snapshot(manifest=manifest, payload=payload)
        path = args.out / f"{record}.json"
        path.write_text(snapshot.model_dump_json(indent=2) + "\n", encoding="utf-8")
        self.emit(
            {
                "ok": True,
                "record": record,
                "path": str(path),
                "snapshot_id": snapshot.snapshot_id(),
                "tracking": args.track,
            }
        )


class ReportCommand(Command):
    name = "report"
    help = "Write a test run's counts and coverage as a markdown table (never gates)"

    def arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--title", required=True, help="Heading above the table, e.g. the job name"
        )
        tests = parser.add_mutually_exclusive_group()
        tests.add_argument("--junit", type=optional_path, help="JUnit XML from pytest --junitxml")
        tests.add_argument("--cargo-test", type=optional_path, help="Log from cargo test")
        self.coverage(parser)

    def run(self, args: Namespace) -> int:
        results = Results.of(
            junit=args.junit,
            cargo_test=args.cargo_test,
            coverage=args.coverage,
            coverage_format=args.coverage_format,
        )
        print(Report(args.title, results).markdown())
        return 0
