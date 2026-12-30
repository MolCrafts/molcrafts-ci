"""The capability rows of `docs/roadmap/*.md`.

A row is any table line with a state per backend (`| Capability | CPU | CUDA | Notes |`).
The rows are the only source. `add` writes an open one, `mark` changes a state (done needs
evidence in this repository), `search` and `problems` read them.
"""

from __future__ import annotations

import difflib
import os
import re
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SOURCE = Path("docs/roadmap")
MARKS = {"✓": "done", "⚡": "done", "◐": "partial", "○": "open"}
SYMBOL = {"done": "✓", "partial": "◐", "open": "○"}
RANK = {None: 0, "open": 0, "partial": 1, "done": 2}
CELL = re.compile(r"(?<!\\)\|")
RULE = re.compile(r"^\|[ :|-]+$")
REGION = re.compile(r"<!-- *([\w-]+):(start|end) *-->")
EVIDENCE = re.compile(r"\[evidence\]\(([^)#]+)\)")
SIMILAR = 0.82


class RoadmapError(ValueError):
    """What the caller has to change, in words."""


@dataclass(frozen=True)
class Config:
    """`docs/roadmap/roadmap.toml`; every key is optional."""

    title: str = "Roadmap"
    url: str = ""
    color: str = "#082E85"
    symbol: str = ""
    columns: tuple[str, ...] = ("CPU", "CUDA")
    chapters: dict[str, str] = field(default_factory=dict)

    @classmethod
    def load(cls, root: Path) -> Config:
        path = root / SOURCE / "roadmap.toml"
        raw = tomllib.loads(path.read_text("utf-8")) if path.is_file() else {}
        if unknown := set(raw) - set(cls.__dataclass_fields__):
            raise RoadmapError(f"{path}: unknown key {', '.join(sorted(unknown))}")
        if "columns" in raw:
            raw["columns"] = tuple(raw["columns"])
        return cls(**raw)


def _slug(text: str) -> str:
    return re.sub(r"[^\w]+", "-", text.casefold()).strip("-")


def _likeness(one: str, other: str) -> float:
    return difflib.SequenceMatcher(None, _slug(one), _slug(other)).ratio()


def _cell(text: str) -> str:
    return re.sub(r"(?<!\\)\|", r"\\|", " ".join(text.split()))


@dataclass(frozen=True)
class Row:
    """One capability: a line of a table in a chapter."""

    path: Path
    line: int
    at: str  # path and line, for people
    section: str
    header: tuple[str, ...]
    cells: tuple[str, ...]
    states: dict[str, str | None]
    generated: bool

    @property
    def chapter(self) -> str:
        return self.path.stem

    @property
    def name_column(self) -> int:
        return self.header.index("Capability") if "Capability" in self.header else 0

    @property
    def name(self) -> str:
        text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", self.cells[self.name_column])
        text = re.sub(r"\\\((.*?)\\\)", r"\1", text)
        return " ".join(text.replace("`", "").replace("**", "").replace("\\", "").split())

    @property
    def id(self) -> str:
        return f"{self.chapter}/{_slug(self.name)}"

    @property
    def level(self) -> int:
        """0 done everywhere, 1 done somewhere, 2 begun, 3 open."""
        states = list(self.states.values())
        if all(s == "done" for s in states):
            return 0
        return 1 if "done" in states else 2 if "partial" in states else 3

    def record(self) -> dict[str, Any]:
        states = {column.lower(): state for column, state in self.states.items()}
        return {"id": self.id, "name": self.name, **states, "section": self.section, "at": self.at}

    def is_like(self, name: str) -> bool:
        """The same words, or one part of a row that lists several ("NPA / Hirshfeld / RESP")."""
        if _likeness(name, self.name) >= SIMILAR:
            return True
        words, parts = set(_slug(name).split("-")), re.split(r"\s*[/,]\s*", self.name)
        return len(parts) > 1 and any(set(_slug(p).split("-")) <= words for p in parts if _slug(p))

    def wrong_width(self) -> str:
        """What is wrong when a cell holds a bare |; empty when nothing is."""
        if len(self.cells) == len(self.header):
            return ""
        return (
            f"{len(self.cells)} cells under {len(self.header)} columns; "
            "write a | inside a cell as \\|"
        )

    def unknown_marks(self) -> list[str]:
        return [
            f"{self.at}: {column} is {self.cells[self.header.index(column)][:12]!r}, "
            "not one of ✓ ⚡ ◐ ○"
            for column, state in self.states.items()
            if state is None
        ]

    def missing_evidence(self) -> list[str]:
        links = EVIDENCE.findall(self.cells[-1])
        return [link for link in links if not (self.path.parent / link).exists()]

    def write(self, cells: Sequence[str], *, below: bool = False) -> None:
        """Put CELLS in place of this line, or on a new one below it."""
        lines = self.path.read_text("utf-8").split("\n")
        first = self.line + 1 if below else self.line
        lines[first : self.line + 1] = ["| " + " | ".join(cells) + " |"]
        part = self.path.with_name(self.path.name + ".part")
        part.write_text("\n".join(lines), encoding="utf-8")
        os.replace(part, self.path)


class Roadmap:
    """The rows of one repository, as they were when this was made."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.config = Config.load(self.root)
        self.rows = [row for path in self._files() for row in self._read(path)]

    def _files(self) -> list[Path]:
        folder = self.root / SOURCE
        named = [folder / f"{stem}.md" for stem in self.config.chapters]
        for path in named:
            if not path.is_file():
                raise RoadmapError(f"no chapter {path.relative_to(self.root)}")
        return [p for p in named or sorted(folder.glob("*.md")) if p.stem != "index"]

    def _read(self, path: Path) -> list[Row]:
        columns = self.config.columns
        lines = path.read_text("utf-8").split("\n")
        rows, section, header, generated = [], "", None, False
        for i, line in enumerate(lines):
            if found := REGION.search(line):
                generated = found[2] == "start"
            if line.startswith("## "):
                section = re.sub(r"^[\d.]+\s*", "", line[3:]).strip()
            if not line.startswith("|"):
                header = None
                continue
            if RULE.match(line):
                continue
            cells = tuple(c.strip() for c in CELL.split(line)[1:-1])
            if i + 1 < len(lines) and RULE.match(lines[i + 1]):
                header = cells if set(columns) <= set(cells) else None
                continue
            if header is None or len(cells) <= max(header.index(c) for c in columns):
                continue
            marks = {c: cells[header.index(c)][:1] for c in columns}
            if set(marks.values()) & {"—", "–", "-"}:
                continue  # does not apply to a backend: no capability to track
            states = {c: MARKS.get(m) for c, m in marks.items()}
            at = f"{path.relative_to(self.root).as_posix()}:{i + 1}"
            rows.append(Row(path, i, at, section, header, cells, states, generated))
        return rows

    def _reread(self, id: str) -> Row:
        return Roadmap(self.root).resolve(id)

    def resolve(self, wanted: str) -> Row:
        """The one row of an id or a name; several or none is an error that lists candidates."""
        key = _slug(wanted.split("/", 1)[-1])
        hits = [r for r in self.rows if r.id == wanted]
        hits = hits or [r for r in self.rows if _slug(r.name) == key]
        if len(hits) == 1:
            return hits[0]
        listed = "".join(f"\n  {r.id}" for r in hits or self.search(wanted)[:5])
        problem = "names several rows" if hits else "is no row"
        raise RoadmapError(f"{wanted!r} {problem}; use an id{':' + listed if listed else ''}")

    def search(self, words: str) -> list[Row]:
        tokens = _slug(words.replace("/", " ")).split("-")
        scored = []
        for row in self.rows:
            text = _slug(f"{row.id} {row.section}")
            share = sum(t in text for t in tokens) / len(tokens)
            likeness = _likeness(words, row.name)
            if share == 1 or likeness > 0.6:
                scored.append((share + likeness, row))
        return [row for _, row in sorted(scored, key=lambda x: -x[0])]

    def add(
        self, name: str, chapter: str, *, section: str = "", note: str = "", new: bool = False
    ) -> tuple[Row, bool]:
        """Write an open row beside the most similar one; an existing row is returned as it is."""
        id = f"{chapter}/{_slug(name)}"
        if known := next((r for r in self.rows if r.id == id), None):
            return known, False
        close = [r for r in self.rows if r.is_like(name)]
        if close and not new:
            listed = "".join(f"\n  {r.id}" for r in close[:5])
            raise RoadmapError(
                f"{name!r} looks like a row that exists; mark that one, or pass --new:{listed}"
            )
        beside = max(self._section(chapter, section), key=lambda r: _likeness(name, r.name))
        filled = {beside.header.index(c): SYMBOL["open"] for c in self.config.columns}
        filled |= {beside.name_column: _cell(name)}
        if note:
            filled |= {len(beside.header) - 1: _cell(note)}
        beside.write([filled.get(i, "") for i in range(len(beside.header))], below=True)
        return self._reread(id), True

    def _section(self, chapter: str, section: str) -> list[Row]:
        """The written rows of the one section of CHAPTER that SECTION names."""
        chapters = sorted({r.chapter for r in self.rows})
        if chapter not in chapters:
            raise RoadmapError(f"no chapter {chapter!r}; one of {', '.join(chapters)}")
        rows = [r for r in self.rows if r.chapter == chapter and not r.generated]
        sections = list(dict.fromkeys(r.section for r in rows))
        named = [s for s in sections if _slug(section) in _slug(s)]
        if len(named) != 1:
            raise RoadmapError(f"name one --section of {chapter}: {'; '.join(sections)}")
        return [r for r in rows if r.section == named[0]]

    def mark(
        self, wanted: str, states: Sequence[str], *, evidence: str = "", note: str = ""
    ) -> Row:
        """Change states, e.g. cpu=done; done needs evidence, a step down needs a note."""
        row = self.resolve(wanted)
        if row.generated:
            raise RoadmapError(f"{row.id} is written by a generator; change what feeds it")
        if wrong := row.wrong_width():
            raise RoadmapError(f"{row.id} has {wrong}")
        changes = self._changes(states)
        if "done" in changes.values():
            self._require_evidence(evidence)
        if not note and any(RANK[s] < RANK[row.states[c]] for c, s in changes.items()):
            raise RoadmapError("a state that goes down needs --note <why>")
        cells = list(row.cells)
        for column, state in changes.items():
            if state != row.states[column]:  # a ⚡ that is done stays ⚡
                cells[row.header.index(column)] = SYMBOL[state]
        extra = [_cell(note)] if note and _cell(note) not in cells[-1] else []
        if evidence:
            link = Path(os.path.relpath(self.root / evidence, row.path.parent)).as_posix()
            if evidence not in cells[-1] and link not in cells[-1]:
                extra.append(f"[evidence]({link})")
        if extra:
            cells[-1] = " ".join([cells[-1], *extra]).strip()
        if tuple(cells) != row.cells:
            row.write(cells)
        return self._reread(row.id)

    def _changes(self, states: Sequence[str]) -> dict[str, str]:
        names = {c.lower(): c for c in self.config.columns}
        changes = {}
        for item in states:
            column, _, state = item.partition("=")
            if column.lower() not in names or state not in SYMBOL:
                raise RoadmapError(
                    f"{item!r}: write <{'|'.join(names)}>=<{'|'.join(SYMBOL)}>, e.g. cpu=done"
                )
            changes[names[column.lower()]] = state
        return changes

    def _require_evidence(self, evidence: str) -> None:
        if not evidence:
            raise RoadmapError("done needs --evidence <file or folder in this repository>")
        proof = (self.root / evidence).resolve()
        if proof == self.root or not proof.is_relative_to(self.root):
            raise RoadmapError(f"{evidence} is not a file or folder inside this repository")
        if not proof.exists():
            raise RoadmapError(f"no evidence at {evidence}")

    def problems(self) -> list[str]:
        """Bare bars, unknown marks, rows that are there twice, evidence that is gone."""
        problems: list[str] = []
        seen: dict[str, str] = {}
        for row in self.rows:
            if wrong := row.wrong_width():
                problems.append(f"{row.at}: {wrong}")
            problems += row.unknown_marks()
            if row.id in seen:
                problems.append(f"{row.at}: {row.id} is there twice, see {seen[row.id]}")
            seen.setdefault(row.id, row.at)
            problems += [f"{row.at}: no evidence at {link}" for link in row.missing_evidence()]
        return problems
