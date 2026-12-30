"""A test run's numbers as a short markdown table, for a GitHub step summary.

The numbers come from the same readers `molci snapshot` uses
(`molcrafts_ci.results`), so what a pull request's summary says and what the
dashboard later shows for the same run cannot disagree.

Reporting only: nothing here compares a number against a threshold, and a
missing or unreadable input is written into the table rather than raised, so a
caller never fails a job over what it measured.
"""

from __future__ import annotations

from typing import Any

from molcrafts_ci.results import ResultFile, Results

NOT_MEASURED = "—"


class Report:
    """The markdown block for one test run.

    One row: passed, failed and skipped counts, then line and branch coverage.
    A column whose input was not given reads "—"; an input that was given but
    is missing or unreadable is named under the table, so an absent number is
    never mistaken for a zero.
    """

    def __init__(self, title: str, results: Results) -> None:
        self.title = title
        self.sources: list[str] = []
        self.problems: list[str] = []
        self.tests = self._read(results.tests)
        self.totals = self._read(results.coverage).get("totals", {})

    def markdown(self) -> str:
        counts = [str(self.tests.get(k, NOT_MEASURED)) for k in ("passed", "failed", "skipped")]
        shares = [self._percent(self.totals.get(k)) for k in ("lines", "branches")]
        lines = [
            f"### {self.title}",
            "",
            "| passed | failed | skipped | line coverage | branch coverage |",
            "| ---: | ---: | ---: | ---: | ---: |",
            f"| {' | '.join(counts + shares)} |",
            "",
        ]
        if self.sources:
            lines += [f"Read from {', '.join(self.sources)}.", ""]
        if self.problems:
            lines += [*(f"- {problem}" for problem in self.problems), ""]
        return "\n".join(lines)

    def _read(self, file: ResultFile | None) -> dict[str, Any]:
        """What FILE says; empty when there is none, or when it cannot be read."""
        if file is None:
            return {}
        if not file.path.is_file():
            self.problems.append(f"`{file.path}` was not produced")
            return {}
        try:
            payload = file.payload()
        except Exception as exc:  # noqa: BLE001 — reported, never raised
            self.problems.append(f"`{file.path}` is unreadable: {exc}")
            return {}
        self.sources.append(f"`{file.path.name}`")
        return payload

    @staticmethod
    def _percent(value: float | None) -> str:
        return NOT_MEASURED if value is None else f"{value:.1f}%"
