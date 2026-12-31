"""The files a test run leaves, read as snapshot payloads.

Every repository in the organisation runs a test suite and measures coverage,
and the answers have the same shape wherever they come from: how many tests
passed, what percentage of the code ran. That shape is engineering
infrastructure, not domain semantics — the frontend already reads it without
being told which record it is looking at — so the readers live here instead of
being copied into each producer repository, where they would drift apart.

What stays out: anything a domain owns. A benchmark payload is not built here.
"""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

# A file with hundreds of uncovered lines bloats every snapshot that mentions
# it, and the dashboard renders the list as one joined cell that stops being
# readable long before that. Measured on molrs: 369 files, a median of 22
# uncovered lines each. Anything truncated is reported as `uncovered_total`,
# so a reader is never shown a partial list that looks complete.
MAX_UNCOVERED_PER_FILE = 50


class ResultFile(ABC):
    """One file a test run left."""

    def __init__(self, path: Path) -> None:
        self.path = path

    @abstractmethod
    def payload(self) -> dict[str, Any]:
        """What the file says; an error when it is not what it should be."""


class Counts(ResultFile):
    """How many tests passed, failed and were skipped."""

    producer: ClassVar[str]


class JUnit(Counts):
    """JUnit XML, which pytest emits (`--junitxml`).

    The format reports what went wrong, not what went right, so passed is what
    is left once failures, errors and skips are taken out.
    """

    producer = "pytest"

    def payload(self) -> dict[str, Any]:
        root = ET.parse(self.path).getroot()
        if root.tag not in ("testsuite", "testsuites"):
            raise ValueError(f"not a JUnit report: {self.path}")
        suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))

        def total(attr: str) -> int:
            return sum(int(s.get(attr) or 0) for s in suites)

        failed, skipped = total("failures") + total("errors"), total("skipped")
        return {"passed": total("tests") - failed - skipped, "failed": failed, "skipped": skipped}


class CargoTest(Counts):
    """The text ``cargo test`` prints.

    One binary prints one ``test result:`` line; a run with several targets
    prints several, and they add up. `ignored` is a skipped test. The word after
    the colon is `ok` or `FAILED`, sometimes wrapped in color.
    """

    producer = "cargo-test"
    _RESULT = re.compile(r"test result: .*?(\d+) passed; (\d+) failed; (\d+) ignored;")

    def payload(self) -> dict[str, Any]:
        lines = self.path.read_text(encoding="utf-8").splitlines()
        results = [found.groups() for line in lines if (found := self._RESULT.search(line))]
        if not results:
            raise ValueError(f"no cargo test summary in {self.path}")
        passed, failed, skipped = (sum(map(int, column)) for column in zip(*results, strict=True))
        return {"passed": passed, "failed": failed, "skipped": skipped}


class Coverage(ResultFile):
    """How much of the code ran, in total and per file."""

    FORMATS: ClassVar[tuple[str, ...]] = ("auto", "coverage.py", "lcov")

    def __init__(self, path: Path, *, source_root: Path | None = None) -> None:
        super().__init__(path)
        self.source_root = source_root

    @staticmethod
    def open(path: Path, *, fmt: str = "auto", source_root: Path | None = None) -> Coverage:
        """A report in either format; `auto` reads `.info`/`.lcov` as LCOV."""
        if fmt not in Coverage.FORMATS:
            raise ValueError(f"coverage format must be one of {', '.join(Coverage.FORMATS)}")
        if fmt == "auto":
            fmt = "lcov" if path.suffix in (".info", ".lcov") else "coverage.py"
        reader = Lcov if fmt == "lcov" else CoveragePy
        return reader(path, source_root=source_root)

    @staticmethod
    def _percents(**measured: tuple[int, int]) -> dict[str, float]:
        """The percentage of each (hit, found); nothing where there was nothing to hit.

        Zero of zero is not 0%: the dashboard would show it as untested.
        """
        return {
            name: round(100.0 * hit / found, 1) for name, (hit, found) in measured.items() if found
        }

    def _file(self, name: str, lines: tuple[int, int], uncovered: Sequence[int]) -> dict[str, Any]:
        kept = sorted(uncovered)[:MAX_UNCOVERED_PER_FILE]
        cut = {"uncovered_total": len(uncovered)} if len(uncovered) > len(kept) else {}
        return {
            "path": self._relative(name),
            **self._percents(lines=lines),
            "uncovered": kept,
            **cut,
        }

    def _relative(self, name: str) -> str:
        """Coverage tools report build paths; a snapshot should carry repo paths.

        llvm-cov writes absolute paths, so an unprocessed payload records the
        runner's directory layout and never matches the same file measured
        elsewhere. coverage.py already reports relative paths and is left alone.
        """
        if self.source_root is None:
            return name
        try:
            return Path(name).relative_to(self.source_root).as_posix()
        except ValueError:
            return name


class CoveragePy(Coverage):
    """coverage.py's JSON report (`--cov-report=json`).

    coverage.py measures statements and branches but not functions. Lines are
    covered statements over statements. Its `percent_covered` is not that: with
    `--cov-branch` it folds the branches in, (statements + branches covered) /
    (statements + branches), which would report one blend as line coverage.
    """

    def payload(self) -> dict[str, Any]:
        data = json.loads(self.path.read_text(encoding="utf-8"))
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("totals"), dict)
            or not {"covered_lines", "num_statements"} <= data["totals"].keys()
            or not isinstance(data.get("files"), dict)
        ):
            raise ValueError(f"not a coverage.py report: {self.path}")
        totals = data["totals"]
        return {
            "totals": self._percents(
                lines=self._lines(totals),
                branches=(totals.get("covered_branches", 0), totals.get("num_branches", 0)),
            ),
            "files": [
                self._file(
                    name, self._lines(info.get("summary", {})), info.get("missing_lines", [])
                )
                for name, info in sorted(data["files"].items())
            ],
        }

    @staticmethod
    def _lines(summary: dict[str, Any]) -> tuple[int, int]:
        return summary.get("covered_lines", 0), summary.get("num_statements", 0)


@dataclass
class _LcovRecord:
    """What a tracefile says about one source file."""

    path: str
    uncovered: list[int] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)

    def read(self, key: str, value: str) -> None:
        if key == "DA":
            number, _, count = value.partition(",")
            if count.split(",")[0] in ("0", "-"):
                self.uncovered.append(int(number))
        else:
            self.counts[key] = self.counts.get(key, 0) + int(value)

    def ratio(self, hit: str, found: str) -> tuple[int, int]:
        return self.counts.get(hit, 0), self.counts.get(found, 0)


class Lcov(Coverage):
    """LCOV tracefile from ``llvm-cov export -format=lcov``.

    Totals are summed from the per-file counters rather than read from a
    summary line, because a tracefile has no summary record.
    """

    _FIELD = re.compile(r"^(SF|DA|LF|LH|BRF|BRH|FNF|FNH):(.*)$")

    def payload(self) -> dict[str, Any]:
        records = self._records()

        def total(hit: str, found: str) -> tuple[int, int]:
            ratios = [record.ratio(hit, found) for record in records]
            return sum(r[0] for r in ratios), sum(r[1] for r in ratios)

        return {
            "totals": self._percents(
                lines=total("LH", "LF"),
                branches=total("BRH", "BRF"),
                functions=total("FNH", "FNF"),
            ),
            "files": [
                self._file(record.path, record.ratio("LH", "LF"), record.uncovered)
                for record in sorted(records, key=lambda record: record.path)
            ],
        }

    def _records(self) -> list[_LcovRecord]:
        records: list[_LcovRecord] = []
        current: _LcovRecord | None = None
        for line in map(str.strip, self.path.read_text(encoding="utf-8").splitlines()):
            if line == "end_of_record":
                records += [current] if current else []
                current = None
            elif found := self._FIELD.match(line):
                key, value = found.groups()
                if key == "SF":
                    if current is not None:
                        raise ValueError(f"unterminated LCOV record in {self.path}")
                    current = _LcovRecord(value)
                elif current is not None:
                    current.read(key, value)
        if current is not None:
            raise ValueError(f"unterminated LCOV record in {self.path}")
        if not records:
            raise ValueError(f"no LCOV records in {self.path}")
        return records


@dataclass(frozen=True)
class Results:
    """What one test run left: its test counts, its coverage, or both."""

    tests: Counts | None = None
    coverage: Coverage | None = None

    @classmethod
    def of(
        cls,
        *,
        junit: Path | None = None,
        cargo_test: Path | None = None,
        coverage: Path | None = None,
        coverage_format: str = "auto",
        source_root: Path | None = None,
    ) -> Results:
        if junit and cargo_test:
            raise ValueError("pass one tests report, not both --junit and --cargo-test")
        tests = JUnit(junit) if junit else CargoTest(cargo_test) if cargo_test else None
        measured = (
            Coverage.open(coverage, fmt=coverage_format, source_root=source_root)
            if coverage
            else None
        )
        return cls(tests, measured)
