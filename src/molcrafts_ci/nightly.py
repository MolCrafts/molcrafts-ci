"""Turn a checkout into the nightly package the `[nightly]` table describes."""

from __future__ import annotations

import re
from datetime import UTC, datetime
from pathlib import Path

from molcrafts_ci.config import Nightly
from molcrafts_ci.release import file_version


class NightlyPackage:
    """The package of the checkout at ROOT, under its nightly name."""

    def __init__(self, root: Path, nightly: Nightly) -> None:
        self.nightly = nightly
        self.pyproject = root / nightly.pyproject
        self.version_file = root / (nightly.version_file or nightly.pyproject)

    def version(self, now: datetime | None = None) -> str:
        """`<version>.dev<YYYYmmddHHMM>`, computed once for every OS of a nightly."""
        stamp = (now or datetime.now(UTC)).strftime("%Y%m%d%H%M")
        return f"{file_version(self.version_file)}.dev{stamp}"

    def stamp(self, version: str) -> None:
        """Rename the package and its partners to their nightly names, at VERSION.

        `[tool.uv.sources]` is dropped, so the package builds against what it
        declares, as a user would install it.
        """
        text = self._with_project(self.pyproject.read_text(encoding="utf-8"), version)
        for package, replacement in self.nightly.rename.items():
            text = self._with_dependency(text, package, replacement)
        text = re.sub(r"(?ms)^\[tool\.uv\.sources\]\n.*?(?=^\[|\Z)", "", text)
        self.pyproject.write_text(text, encoding="utf-8")

    def _with_project(self, text: str, version: str) -> str:
        """TEXT with the nightly name and a static version in [project].

        A `dynamic` version, read from Cargo.toml or a module, would be the release's.
        """
        table = re.search(r"(?m)^\[project\]\s*$", text)
        if not table:
            raise RuntimeError("pyproject.toml has no [project] table")
        following = re.compile(r"(?m)^\[").search(text, table.end())
        start, end = table.end(), following.start() if following else len(text)
        body, renamed = re.subn(
            r'(?m)^name\s*=\s*"[^"]+"',
            f'name = "{self.nightly.package}"',
            text[start:end],
            count=1,
        )
        if not renamed:
            raise RuntimeError(f'no `name = "..."` in [project] of {self.pyproject}')
        body = re.sub(r'(?m)^version\s*=\s*"[^"]*"\n', "", body)
        body = re.sub(r"(?m)^dynamic\s*=\s*\[([^\]]*)\]\n", self._without_version, body)
        body = re.sub(r'(?m)^(name\s*=\s*"[^"]+"\n)', rf'\1version = "{version}"\n', body, count=1)
        return text[:start] + body + text[end:]

    def _with_dependency(self, text: str, package: str, replacement: str) -> str:
        """TEXT with the nightly of a partner, on the minor line the release declared.

        "molcrafts-molrs>=0.19.0,<0.20" -> "molcrafts-molrs-nightly>=0.19.0.dev0"
        """

        def nightly(found: re.Match[str]) -> str:
            floor = re.search(r">=\s*(\d+)\.(\d+)", found["spec"] or "")
            minimum = f"{floor[1]}.{floor[2]}.0.dev0" if floor else "0.0.0.dev0"
            return f'"{replacement}>={minimum}"'

        text, count = re.subn(
            rf'"{re.escape(package)}(?:\[[^\]]*\])?\s*(?P<spec>[<>=!~][^"]*)?"', nightly, text
        )
        if not count:
            raise RuntimeError(f"nightly.rename: {package} is not a dependency in {self.pyproject}")
        return text

    @staticmethod
    def _without_version(dynamic: re.Match[str]) -> str:
        items = [item.strip() for item in dynamic[1].split(",")]
        kept = [item for item in items if item and item.strip("\"'") != "version"]
        return f"dynamic = [{', '.join(kept)}]\n" if kept else ""
