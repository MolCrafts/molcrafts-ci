"""`molci roadmap`: the capability rows of `docs/roadmap/*.md`, for agents and for readers.

A row is any table line with a state per backend (`| Capability | CPU | CUDA | Notes |`).
The rows are the only source. `add` writes an open one, `mark` changes a state (done needs
evidence in this repository), `find` and `verify` read them, and `render` draws the map, the
README part and the data of the interactive page. Drawings are never committed on a
feature branch, so branches that work side by side touch one line each.
"""

from __future__ import annotations

import argparse
import difflib
import html
import json
import math
import os
import re
import sys
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SOURCE = Path("docs/roadmap")
MARKS = {"✓": "done", "⚡": "done", "◐": "partial", "○": "open"}
SYMBOL = {"done": "✓", "partial": "◐", "open": "○"}
README_START, README_END = "<!-- roadmap:start -->", "<!-- roadmap:end -->"
CELL = re.compile(r"(?<!\\)\|")
RULE = re.compile(r"^\|[ :|-]+$")
REGION = re.compile(r"<!-- *([\w-]+):(start|end) *-->")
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


@dataclass
class Row:
    path: Path
    line: int
    chapter: str
    section: str
    header: tuple[str, ...]
    cells: list[str]
    states: dict[str, str | None]
    generated: bool

    @property
    def name(self) -> str:
        return _plain(self.cells[_name_column(self.header)])

    @property
    def whole(self) -> bool:
        return len(self.cells) == len(self.header)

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

    def record(self, root: Path) -> dict[str, Any]:
        where = f"{self.path.relative_to(root).as_posix()}:{self.line + 1}"
        states = {k.lower(): v for k, v in self.states.items()}
        return {
            "id": self.id,
            "name": self.name,
            **states,
            "section": self.section,
            "at": where,
        }


def _plain(text: str) -> str:
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"\\\((.*?)\\\)", r"\1", text)
    return " ".join(text.replace("`", "").replace("**", "").replace("\\", "").split())


def _slug(text: str) -> str:
    return re.sub(r"[^\w]+", "-", text.casefold()).strip("-")


def _name_column(header: tuple[str, ...]) -> int:
    return header.index("Capability") if "Capability" in header else 0


def read(root: Path, config: Config) -> list[Row]:
    folder = root / SOURCE
    files = [folder / f"{stem}.md" for stem in config.chapters] or sorted(folder.glob("*.md"))
    rows: list[Row] = []
    for path in files:
        if not path.is_file():
            raise RoadmapError(f"no chapter {path.relative_to(root)}")
        if path.stem != "index":
            rows += _read_chapter(path, config)
    return rows


def _read_chapter(path: Path, config: Config) -> list[Row]:
    lines = path.read_text("utf-8").split("\n")
    rows, section, header, region = [], "", None, False
    for i, line in enumerate(lines):
        if found := REGION.search(line):
            region = found[2] == "start"
        if line.startswith("## "):
            section = re.sub(r"^[\d.]+\s*", "", line[3:]).strip()
        if not line.startswith("|"):
            header = None
            continue
        if RULE.match(line):
            continue
        cells = [c.strip() for c in CELL.split(line)[1:-1]]
        if i + 1 < len(lines) and RULE.match(lines[i + 1]):
            header = tuple(cells) if set(config.columns) <= set(cells) else None
            continue
        if header is None or len(cells) <= max(header.index(c) for c in config.columns):
            continue
        marks = {c: cells[header.index(c)][:1] for c in config.columns}
        if set(marks.values()) & {"—", "–", "-"}:
            continue  # does not apply to a backend: no capability to track
        states = {c: MARKS.get(m) for c, m in marks.items()}
        rows.append(Row(path, i, path.stem, section, header, cells, states, region))
    return rows


# -- what an agent runs -------------------------------------------------------


def resolve(rows: list[Row], wanted: str) -> Row:
    """The one row of an id or a name; several or none is an error that lists candidates."""
    key = _slug(wanted.split("/", 1)[-1])
    hits = [r for r in rows if r.id == wanted] or [r for r in rows if _slug(r.name) == key]
    if len(hits) == 1:
        return hits[0]
    near = hits or search(rows, wanted)[:5]
    listed = "".join(f"\n  {r.id}" for r in near)
    problem = "names several rows" if hits else "is no row"
    raise RoadmapError(f"{wanted!r} {problem}; use an id{':' + listed if listed else ''}")


def search(rows: list[Row], words: str) -> list[Row]:
    tokens = _slug(words.replace("/", " ")).split("-")
    scored = []
    for row in rows:
        text = _slug(f"{row.id} {row.section}")
        share = sum(t in text for t in tokens) / len(tokens)
        ratio = difflib.SequenceMatcher(None, _slug(words), _slug(row.name)).ratio()
        if share == 1 or ratio > 0.6:
            scored.append((share + ratio, row))
    return [row for _, row in sorted(scored, key=lambda x: -x[0])]


def _alike(name: str, other: str) -> bool:
    """The same words, or one part of a row that lists several ("NPA / Hirshfeld / RESP")."""
    words, slug = set(_slug(name).split("-")), _slug(other)
    if difflib.SequenceMatcher(None, _slug(name), slug).ratio() >= SIMILAR:
        return True
    parts = re.split(r"\s*[/,]\s*", other)
    return len(parts) > 1 and any(set(_slug(p).split("-")) <= words for p in parts if _slug(p))


def _write_line(row: Row, cells: list[str], *, insert: bool = False) -> None:
    text = row.path.read_text("utf-8")
    lines = text.split("\n")
    new = "| " + " | ".join(cells) + " |"
    if insert:
        lines.insert(row.line + 1, new)
    else:
        lines[row.line] = new
    part = row.path.with_name(row.path.name + ".part")
    part.write_text("\n".join(lines), encoding="utf-8")
    os.replace(part, row.path)


def _cell(text: str) -> str:
    return re.sub(r"(?<!\\)\|", r"\\|", " ".join(text.split()))


def add(root: Path, config: Config, name: str, chapter: str, section: str, note: str, new: bool):
    """Write an open row beside the most similar one; an existing row is returned as it is."""
    rows = read(root, config)
    if known := next((r for r in rows if r.id == f"{chapter}/{_slug(name)}"), None):
        return known, False
    slug = _slug(name)
    close = [r for r in rows if _alike(name, r.name)]
    if close and not new:
        listed = "".join(f"\n  {r.id}" for r in close[:5])
        raise RoadmapError(
            f"{name!r} looks like a row that exists; mark that one, or pass --new:{listed}"
        )
    chapters = sorted({r.chapter for r in rows})
    if chapter not in chapters:
        raise RoadmapError(f"no chapter {chapter!r}; one of {', '.join(chapters)}")
    tables = [r for r in rows if r.chapter == chapter and not r.generated]
    sections = list(dict.fromkeys(r.section for r in tables))
    if section:
        sections = [s for s in sections if _slug(section) in _slug(s)]
    if len(sections) != 1:
        found = list(dict.fromkeys(r.section for r in tables))
        raise RoadmapError(f"name one --section of {chapter}: {'; '.join(found)}")
    inside = [r for r in tables if r.section == sections[0]]
    beside = max(inside, key=lambda r: difflib.SequenceMatcher(None, slug, _slug(r.name)).ratio())
    cells = ["" for _ in beside.header]
    cells[_name_column(beside.header)] = _cell(name)
    for column in config.columns:
        cells[beside.header.index(column)] = SYMBOL["open"]
    if note:
        cells[-1] = _cell(note)
    _write_line(beside, cells, insert=True)
    return resolve(read(root, config), f"{chapter}/{slug}"), True


def _wrong(row: Row) -> str:
    return f"{len(row.cells)} cells under {len(row.header)} columns; write a | inside a cell as \\|"


def mark(root: Path, config: Config, wanted: str, states: list[str], evidence: str, note: str):
    row = resolve(read(root, config), wanted)
    if row.generated:
        raise RoadmapError(f"{row.id} is written by a generator; change what feeds it")
    if not row.whole:
        raise RoadmapError(f"{row.id} has {_wrong(row)}")
    names = {c.lower(): c for c in config.columns}
    changes = {}
    for item in states:
        column, _, state = item.partition("=")
        if column.lower() not in names or state not in SYMBOL:
            raise RoadmapError(
                f"{item!r}: write <{'|'.join(names)}>=<{'|'.join(SYMBOL)}>, e.g. cpu=done"
            )
        changes[names[column.lower()]] = state
    if "done" in changes.values():
        if not evidence:
            raise RoadmapError("done needs --evidence <file or folder in this repository>")
        proof = (root / evidence).resolve()
        if proof == root.resolve() or not proof.is_relative_to(root.resolve()):
            raise RoadmapError(f"{evidence} is not a file or folder inside this repository")
        if not proof.exists():
            raise RoadmapError(f"no evidence at {evidence}")
    rank = {"open": 0, None: 0, "partial": 1, "done": 2}
    if not note and any(rank[s] < rank[row.states[c]] for c, s in changes.items()):
        raise RoadmapError("a state that goes down needs --note <why>")
    cells = list(row.cells)
    for column, state in changes.items():
        if state != row.states[column]:  # a ⚡ that is done stays ⚡
            cells[row.header.index(column)] = SYMBOL[state]
    extra = []
    if evidence:
        link = Path(os.path.relpath(root / evidence, row.path.parent)).as_posix()
        if evidence not in cells[-1] and link not in cells[-1]:
            extra.append(f"[evidence]({link})")
    if note and _cell(note) not in cells[-1]:
        extra.insert(0, _cell(note))
    if extra:
        cells[-1] = " ".join([cells[-1], *extra]).strip()
    if cells != row.cells:
        _write_line(row, cells)
    return resolve(read(root, config), row.id)


def _unknown_marks(root: Path, row: Row) -> list[str]:
    at = row.record(root)["at"]
    return [
        f"{at}: {column} is {row.cells[row.header.index(column)][:12]!r}, not one of ✓ ⚡ ◐ ○"
        for column, state in row.states.items()
        if state is None
    ]


def verify(root: Path, config: Config) -> list[str]:
    rows, problems, seen = read(root, config), [], {}
    for row in rows:
        at = row.record(root)["at"]
        if not row.whole:
            problems.append(f"{at}: {_wrong(row)}")
        problems += _unknown_marks(root, row)
        if row.id in seen:
            problems.append(f"{at}: {row.id} is there twice, see {seen[row.id]}")
        seen.setdefault(row.id, at)
        for link in re.findall(r"\[evidence\]\(([^)#]+)\)", row.cells[-1]):
            if not (row.path.parent / link).exists():
                problems.append(f"{at}: no evidence at {link}")
    return problems


# -- what readers see ---------------------------------------------------------


def snapshot(root: Path, config: Config) -> dict[str, Any]:
    rows = read(root, config)
    if unknown := [problem for row in rows for problem in _unknown_marks(root, row)]:
        raise RoadmapError("cannot draw a row without its state:\n" + "\n".join(unknown))
    chapters = []
    for stem in config.chapters or sorted({r.chapter for r in rows}):
        items = sorted((r for r in rows if r.chapter == stem), key=lambda r: r.level)
        name = config.chapters.get(stem) or _title(root / SOURCE / f"{stem}.md")
        listed = [{"name": r.name, "level": r.level, "section": r.section} for r in items]
        if listed:
            chapters.append({"id": stem, "name": name, "items": listed})
    every = " and ".join(config.columns)
    return {
        "schema": "molcrafts.roadmap/1",
        "title": config.title,
        "color": config.color,
        "labels": [
            every,
            "One backend" if len(config.columns) == 2 else "Some",
            "Partial",
            "Not started",
        ],
        "symbol": _symbol(root, config),
        "chapters": chapters,
    }


def _title(path: Path) -> str:
    found = re.search(r"^# (.+)$", path.read_text("utf-8"), re.M)
    return found[1].strip() if found else path.stem


def _symbol(root: Path, config: Config) -> dict[str, Any] | None:
    if not config.symbol:
        return None
    text = (root / config.symbol).read_text("utf-8")
    box = re.search(r'viewBox="([^"]+)"', text)
    if not box:
        raise RoadmapError(f"{config.symbol} has no viewBox")
    return {
        "box": [float(v) for v in box[1].split()],
        "paths": re.findall(r'<path[^>]*\sd="([^"]+)"', text),
    }


def _themes(color: str) -> dict[str, dict[str, Any]]:
    line_dark, line_light = "#8FA5DD", "#8595BF"
    return {
        "dark": {"bg": color, "ink": "#F5F7FB", "soft": "#C9D6F7", "line": line_dark,
                 "dots": ["#FFFFFF", "#7FA8FF", "#FF8A66"]},
        "light": {"bg": "#F5F7FB", "ink": color, "soft": "#41527F", "line": line_light,
                  "dots": [color, "#6E97F0", "#EB5E30"]},
    }  # fmt: skip


def _dot(theme: dict[str, Any], level: int, x: float, y: float, r: float) -> str:
    paint = (
        f'fill="none" stroke="{theme["line"]}" stroke-width="1.7"'
        if level == 3
        else f'fill="{theme["dots"][level]}"'
    )
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" {paint}/>'


def _flower(chapters: list[dict[str, Any]], theme: dict[str, Any]) -> str:
    """One petal per chapter, one dot per capability, the most finished nearest the centre."""
    out, step = [], 17
    turn = 2 * math.pi / len(chapters)
    for i, chapter in enumerate(chapters):
        middle, width = turn * i - math.pi / 2, turn - math.radians(6)
        items, radius, dots = list(chapter["items"]), max(100.0, 8 * len(chapters)), []
        while items:
            room = int(radius * width / step) + 1
            ring, items = items[:room], items[room:]
            for j, item in enumerate(ring):
                angle = middle + (j - (len(ring) - 1) / 2) * step / radius
                x, y = radius * math.cos(angle), radius * math.sin(angle)
                dots.append(_dot(theme, item["level"], x, y, 6))
            radius += step
        cos, sin = math.cos(middle), math.sin(middle)
        side = "start" if cos > 0.2 else "end" if cos < -0.2 else "middle"
        drop = 14 if sin > 0.5 else -4 if sin < -0.5 else 5
        out.append(
            f'<g class="p" style="animation-delay:{i / 2}s">{"".join(dots)}</g>'
            f'<text x="{(radius + 6) * cos:.1f}" y="{(radius + 6) * sin + drop:.1f}" text-anchor="{side}" '
            f'fill="{theme["soft"]}" font-size="19" font-weight="600">{html.escape(chapter["name"])}</text>'
        )
    return "".join(out)


FONT = "'Red Hat Display','Segoe UI',-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif"
MOTION = (
    ".p{animation:b 6s ease-in-out infinite}@keyframes b{0%,24%,100%{opacity:1}12%{opacity:.45}}"
    "@media (prefers-reduced-motion:reduce){.p{animation:none}}"
)


def _count(items: list[dict[str, Any]]) -> list[int]:
    return [sum(i["level"] == level for i in items) for level in range(4)]


def _card(data: dict[str, Any], theme: dict[str, Any]) -> str:
    items = [i for c in data["chapters"] for i in c["items"]]
    count, labels = _count(items), data["labels"]
    legend = "".join(
        _dot(theme, n, 51, 284 + 30 * (n - 1), 6.5)
        + f'<text x="68" y="{290 + 30 * (n - 1)}" font-size="16" fill="{theme["soft"]}">'
        f'<tspan font-weight="800" fill="{theme["ink"]}">{count[n]}</tspan> {labels[n].lower()}</text>'
        for n in (1, 2, 3)
    )
    symbol = ""
    if data["symbol"]:
        x, y, w, h = data["symbol"]["box"]
        scale = 115 / max(w, h)
        paths = "".join(f'<path d="{html.escape(d)}"/>' for d in data["symbol"]["paths"])
        symbol = (
            f'<g transform="scale({scale:.3f}) translate({-x - w / 2:.1f},{-y - h / 2:.1f})" '
            f'fill="{theme["ink"]}">{paths}</g>'
        )
    say = f"{data['title']}: {count[0]} of {len(items)} capabilities are done on {labels[0]}"
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 440" width="880" height="440" role="img" '
        f'aria-label="{html.escape(say)}" font-family="{FONT}"><style>{MOTION}</style>'
        f'<rect width="880" height="440" rx="20" fill="{theme["bg"]}"/>'
        f'<g fill="{theme["ink"]}"><text x="44" y="70" font-size="17" font-weight="700">{html.escape(data["title"])}</text>'
        f'<text x="40" y="176" font-size="104" font-weight="800" letter-spacing="-3">{count[0]}</text>'
        f'<g font-size="21" font-weight="700"><text x="44" y="212">of {len(items)} capabilities</text>'
        f'<text x="44" y="239">done on {html.escape(labels[0])}</text></g></g>{legend}'
        f'<g transform="translate(580,226) scale(.64)">{_flower(data["chapters"], theme)}{symbol}</g></svg>\n'
    )


def _strip(items: list[dict[str, Any]], theme: dict[str, Any]) -> str:
    dots = "".join(_dot(theme, i["level"], 6.5 + 13 * n, 7, 4.6) for n, i in enumerate(items))
    width = 13 * len(items)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 14" width="{width}" height="14">{dots}</svg>\n'


def _readme(data: dict[str, Any], base: str) -> str:
    base = base.rstrip("/")

    def picture(name: str, alt: str, more: str = "") -> str:
        return (
            f'<picture><source media="(prefers-color-scheme: dark)" srcset="{base}/{name}-dark.svg">'
            f'<img src="{base}/{name}-light.svg" alt="{html.escape(alt)}"{more}></picture>'
        )

    card = picture("card", data["title"], ' width="100%"')
    out = [f'<p align="center"><a href="{base}/">{card}</a></p>']
    for chapter in data["chapters"]:
        count, items = _count(chapter["items"]), chapter["items"]
        body = "\n".join(
            f"<p>{picture(f'state-{n}', '')} <b>{html.escape(label)}</b> <sub>{count[n]}</sub></p>\n<p>"
            + " ".join(f"<kbd>{html.escape(i['name'])}</kbd>" for i in items if i["level"] == n)
            + "</p>"
            for n, label in enumerate(data["labels"])
            if count[n]
        )
        out.append(
            f"<details>\n<summary><b>{html.escape(chapter['name'])}</b> &nbsp;<sub>{count[0]} of {len(items)} done"
            f"</sub><br>{picture(chapter['id'], '')}</summary>\n<br>\n{body}\n</details>"
        )
    return "\n\n".join(out)


def render(root: Path, config: Config, out: Path | None, readme: Path | None) -> list[Path]:
    data, written = snapshot(root, config), []

    def put(path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        written.append(path)

    if out:
        for kind, theme in _themes(config.color).items():
            put(out / f"card-{kind}.svg", _card(data, theme))
            for chapter in data["chapters"]:
                put(out / f"{chapter['id']}-{kind}.svg", _strip(chapter["items"], theme))
            for level in range(4):
                put(out / f"state-{level}-{kind}.svg", _strip([{"level": level}], theme))
        put(out / "roadmap.json", json.dumps(data, ensure_ascii=False) + "\n")
        assets = Path(__file__).parent / "assets"
        put(out / "roadmap.js", (assets / "roadmap.js").read_text("utf-8"))
        page = (assets / "roadmap.html").read_text("utf-8")
        put(out / "index.html", page.replace("{{title}}", html.escape(config.title)))
    if readme:
        if not config.url:
            raise RoadmapError(f"set url in {SOURCE}/roadmap.toml: where the pictures are served")
        text = readme.read_text("utf-8")
        if text.count(README_START) != 1 or text.count(README_END) != 1:
            raise RoadmapError(f"{readme} needs one line {README_START} and one {README_END}")
        head, rest = text.split(README_START)
        tail = rest.split(README_END)[1]
        put(readme, f"{head}{README_START}\n\n{_readme(data, config.url)}\n\n{README_END}{tail}")
    return written


# -- command line -------------------------------------------------------------


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="molci roadmap", description=__doc__.split("\n\n")[1])
    sub = parser.add_subparsers(dest="verb", required=True)
    p = sub.add_parser("find", help="rows that match words, or all")
    p.add_argument("words", nargs="*")
    p = sub.add_parser("add", help="write an open row (an empty dot)")
    p.add_argument("name")
    p.add_argument("--chapter", required=True)
    p.add_argument("--section", default="")
    p.add_argument("--note", default="")
    p.add_argument("--new", action="store_true", help="although a similar row exists")
    p = sub.add_parser("mark", help="change states, e.g. cpu=done cuda=partial")
    p.add_argument("row", help="id or name")
    p.add_argument("states", nargs="+", metavar="backend=done|partial|open")
    p.add_argument("--evidence", default="", help="file or folder in this repository")
    p.add_argument("--note", default="")
    sub.add_parser("verify", help="marks, duplicates and evidence links (for a commit hook)")
    p = sub.add_parser("render", help="pictures and page, and the README part")
    p.add_argument("--out", type=Path)
    p.add_argument("--readme", type=Path)
    for each in sub.choices.values():
        each.add_argument("--root", type=Path, default=Path("."))
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        config = Config.load(root)
        if args.verb == "find":
            rows = read(root, config)
            found = search(rows, " ".join(args.words)) if args.words else rows
            for row in found:
                print(json.dumps(row.record(root), ensure_ascii=False))
            return 0 if found else 1
        if args.verb == "verify":
            problems = verify(root, config)
            print("\n".join(problems) or f"{len(read(root, config))} rows are consistent")
            return 1 if problems else 0
        if args.verb == "render":
            if not (args.out or args.readme):
                parser.error("render needs --out or --readme")
            print(f"{len(render(root, config, args.out, args.readme))} files")
            return 0
        if args.verb == "add":
            row, new = add(root, config, args.name, args.chapter, args.section, args.note, args.new)
            print(json.dumps({"added": new, **row.record(root)}, ensure_ascii=False))
            return 0
        row = mark(root, config, args.row, args.states, args.evidence, args.note)
        print(json.dumps(row.record(root), ensure_ascii=False))
        return 0
    except (RoadmapError, tomllib.TOMLDecodeError) as error:
        print(f"molci roadmap: {error}", file=sys.stderr)
        return 2
