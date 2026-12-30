"""What readers see of a roadmap: the map, the README part and the interactive page."""

from __future__ import annotations

import html
import itertools
import json
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from molcrafts_ci.roadmap.table import SOURCE, Roadmap, RoadmapError

README_START, README_END = "<!-- roadmap:start -->", "<!-- roadmap:end -->"
ASSETS = Path(__file__).parents[1] / "assets"
FONT = "'Red Hat Display','Segoe UI',-apple-system,BlinkMacSystemFont,Helvetica,Arial,sans-serif"
MOTION = (
    ".p{animation:b 6s ease-in-out infinite}@keyframes b{0%,24%,100%{opacity:1}12%{opacity:.45}}"
    "@media (prefers-reduced-motion:reduce){.p{animation:none}}"
)


STEP, LABEL = 17, 19  # of the flower: between two dots, and the font size of the names
PITCH, PER_LINE = (
    10.5,
    79,
)  # of the lines of dots: one line is as wide as a README on GitHub, 830 pixels


def _count(items: Sequence[dict[str, Any]]) -> list[int]:
    return [sum(i["level"] == level for i in items) for level in range(4)]


def arrange(chapters: Sequence[dict[str, Any]]) -> list[float]:
    """Give each dot and name its place in the flower, and return the box around all of them.

    One petal per chapter, one dot per capability, the most finished nearest the centre. A petal with more dots is
    wider and longer. A name stands at the end of its petal, clear of all dots and other names.
    """
    share = [math.sqrt(len(chapter["items"])) for chapter in chapters]
    turn, middle = 2 * math.pi / sum(share), -math.pi / 2 - math.pi * share[0] / sum(share)
    taken: list[tuple[float, float, float, float]] = []  # left, top, right, bottom
    ends = []
    for chapter, part in zip(chapters, share, strict=True):
        middle += turn * part / 2
        items, radius, start = chapter["items"], max(100.0, 8 * len(chapters)), 0
        while start < len(items):
            ring = items[start : start + int(max(0, radius * turn * part - 1.2 * STEP) / STEP) + 1]
            for j, item in enumerate(ring):
                angle = middle + (j - (len(ring) - 1) / 2) * STEP / radius
                x, y = item["at"] = [
                    round(radius * math.cos(angle), 1),
                    round(radius * math.sin(angle), 1),
                ]
                taken.append((x - 7, y - 7, x + 7, y + 7))
            start += len(ring)
            radius += STEP
        ends.append((middle, radius + 6))
        middle += turn * part / 2
    for chapter, (angle, radius) in zip(chapters, ends, strict=True):
        cos, sin = math.cos(angle), math.sin(angle)
        wide = 0.6 * LABEL * len(chapter["name"])
        sides = sorted(
            {"start": 0.0, "middle": wide / 2, "end": wide}.items(),
            key=lambda s: abs(s[1] / wide - (1 - cos) / 2),
        )
        for out, (side, before) in ((out, side) for out in itertools.count(0, 4) for side in sides):
            x, y = (radius + out) * cos - before, (radius + out) * sin + 5 + 9 * sin
            chapter["label"] = [round(x + before, 1), round(y, 1), side]
            box = (x, y - 0.8 * LABEL, x + wide, y + 0.3 * LABEL)
            if not any(
                box[0] < o[2] and o[0] < box[2] and box[1] < o[3] and o[1] < box[3] for o in taken
            ):
                break
        taken.append(box)
    left, top, right, bottom = zip(*taken, strict=True)
    return [
        round(v, 1) for v in (min(left), min(top), max(right) - min(left), max(bottom) - min(top))
    ]


@dataclass(frozen=True)
class Theme:
    """The colors of one drawing, and the shapes drawn in them."""

    bg: str
    ink: str
    soft: str
    line: str
    dots: tuple[str, str, str]

    @classmethod
    def dark(cls, color: str) -> Theme:
        return cls(color, "#F5F7FB", "#C9D6F7", "#8FA5DD", ("#FFFFFF", "#7FA8FF", "#FF8A66"))

    @classmethod
    def light(cls, color: str) -> Theme:
        return cls("#F5F7FB", color, "#41527F", "#8595BF", (color, "#6E97F0", "#EB5E30"))

    def dot(self, level: int, x: float, y: float, r: float) -> str:
        paint = (
            f'fill="none" stroke="{self.line}" stroke-width="1.7"'
            if level == 3
            else f'fill="{self.dots[level]}"'
        )
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" {paint}/>'

    def strip(self, levels: Sequence[int], line: int = PER_LINE) -> str:
        """Lines of dots. Every picture is as wide as a full line, so that a page scales the dots of all alike."""
        dots = "".join(
            self.dot(level, PITCH * (n % line + 0.5), PITCH * (n // line + 0.5), 3.7)
            for n, level in enumerate(levels)
        )
        width, height = math.ceil(PITCH * line), math.ceil(PITCH * math.ceil(len(levels) / line))
        size = f'viewBox="0 0 {width} {height}" width="{width}" height="{height}"'
        return f'<svg xmlns="http://www.w3.org/2000/svg" {size}>{dots}</svg>\n'

    def flower(self, chapters: Sequence[dict[str, Any]]) -> str:
        """The petals where arrange() puts them."""
        petals = []
        for i, chapter in enumerate(chapters):
            dots = "".join(self.dot(item["level"], *item["at"], 6) for item in chapter["items"])
            x, y, anchor = chapter["label"]
            petals.append(
                f'<g class="p" style="animation-delay:{i / 2}s">{dots}</g>'
                f'<text x="{x}" y="{y}" text-anchor="{anchor}" '
                f'fill="{self.soft}" font-size="{LABEL}" font-weight="600">{html.escape(chapter["name"])}</text>'
            )
        return "".join(petals)

    def legend(self, count: Sequence[int], labels: Sequence[str]) -> str:
        return "".join(
            self.dot(n, 51, 284 + 30 * (n - 1), 6.5)
            + f'<text x="68" y="{290 + 30 * (n - 1)}" font-size="16" fill="{self.soft}">'
            f'<tspan font-weight="800" fill="{self.ink}">{count[n]}</tspan> {labels[n].lower()}</text>'
            for n in (1, 2, 3)
        )

    def symbol(self, symbol: dict[str, Any] | None) -> str:
        if not symbol:
            return ""
        x, y, w, h = symbol["box"]
        scale = 115 / max(w, h)
        paths = "".join(f'<path d="{html.escape(d)}"/>' for d in symbol["paths"])
        return (
            f'<g transform="scale({scale:.3f}) translate({-x - w / 2:.1f},{-y - h / 2:.1f})" '
            f'fill="{self.ink}">{paths}</g>'
        )

    def card(self, data: dict[str, Any]) -> str:
        """The map: how much is done, and the flower."""
        items = [i for c in data["chapters"] for i in c["items"]]
        count, labels = _count(items), data["labels"]
        x, y, w, h = data["box"]
        scale = min(516 / w, 404 / h, 0.8)  # the room to the right of the numbers
        place = f"translate({603 - scale * (x + w / 2):.1f},{220 - scale * (y + h / 2):.1f}) scale({scale:.3f})"
        say = f"{data['title']}: {count[0]} of {len(items)} capabilities are done on {labels[0]}"
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 440" width="880" height="440" role="img" '
            f'aria-label="{html.escape(say)}" font-family="{FONT}"><style>{MOTION}</style>'
            f'<rect width="880" height="440" rx="20" fill="{self.bg}"/>'
            f'<g fill="{self.ink}"><text x="44" y="70" font-size="17" font-weight="700">{html.escape(data["title"])}</text>'
            f'<text x="40" y="176" font-size="104" font-weight="800" letter-spacing="-3">{count[0]}</text>'
            f'<g font-size="21" font-weight="700"><text x="44" y="212">of {len(items)} capabilities</text>'
            f'<text x="44" y="239">done on {html.escape(labels[0])}</text></g></g>{self.legend(count, labels)}'
            f'<g transform="{place}">{self.flower(data["chapters"])}{self.symbol(data["symbol"])}</g></svg>\n'
        )


class Drawing:
    """The files drawn from the rows of a roadmap."""

    def __init__(self, roadmap: Roadmap) -> None:
        self.roadmap = roadmap
        self.config = roadmap.config
        self.data = self._data()

    def write_site(self, out: Path) -> int:
        """The pictures, the interactive page and its data; how many files."""
        chapters = self.data["chapters"]
        files = {}
        for kind, theme in (
            ("dark", Theme.dark(self.config.color)),
            ("light", Theme.light(self.config.color)),
        ):
            files[f"card-{kind}.svg"] = theme.card(self.data)
            for chapter in chapters:
                levels = [item["level"] for item in chapter["items"]]
                files[f"{chapter['id']}-{kind}.svg"] = theme.strip(levels)
            files |= {f"state-{level}-{kind}.svg": theme.strip([level], 1) for level in range(4)}
        files["roadmap.json"] = json.dumps(self.data, ensure_ascii=False) + "\n"
        files["roadmap.js"] = (ASSETS / "roadmap.js").read_text("utf-8")
        page = (ASSETS / "roadmap.html").read_text("utf-8")
        files["index.html"] = page.replace("{{title}}", html.escape(self.config.title))
        out.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (out / name).write_text(text, encoding="utf-8")
        return len(files)

    def write_readme(self, readme: Path) -> int:
        """The part of README between the two roadmap comments; how many files."""
        if not self.config.url:
            raise RoadmapError(f"set url in {SOURCE}/roadmap.toml: where the pictures are served")
        text = readme.read_text("utf-8")
        if text.count(README_START) != 1 or text.count(README_END) != 1:
            raise RoadmapError(f"{readme} needs one line {README_START} and one {README_END}")
        head, rest = text.split(README_START)
        tail = rest.split(README_END)[1]
        text = f"{head}{README_START}\n\n{self._readme()}\n\n{README_END}{tail}"
        readme.write_text(text, encoding="utf-8")
        return 1

    def _data(self) -> dict[str, Any]:
        """The data of the interactive page."""
        rows, columns = self.roadmap.rows, self.config.columns
        if unknown := [problem for row in rows for problem in row.unknown_marks()]:
            raise RoadmapError("cannot draw a row without its state:\n" + "\n".join(unknown))
        chapters = []
        for stem in self.config.chapters or sorted({r.chapter for r in rows}):
            items = sorted((r for r in rows if r.chapter == stem), key=lambda r: r.level)
            listed = [{"name": r.name, "level": r.level, "section": r.section} for r in items]
            if listed:
                name = self.config.chapters.get(stem) or self._title(items[0].path)
                chapters.append({"id": stem, "name": name, "items": listed})
        if not chapters:
            raise RoadmapError(f"no rows under {' and '.join(columns)} in {SOURCE}")
        some = "One backend" if len(columns) == 2 else "Some"
        return {
            "schema": "molcrafts.roadmap/1",
            "title": self.config.title,
            "color": self.config.color,
            "labels": [" and ".join(columns), some, "Partial", "Not started"],
            "symbol": self._symbol(),
            "box": arrange(chapters),
            "chapters": chapters,
        }

    @staticmethod
    def _title(path: Path) -> str:
        found = re.search(r"^# (.+)$", path.read_text("utf-8"), re.M)
        return found[1].strip() if found else path.stem

    def _symbol(self) -> dict[str, Any] | None:
        if not self.config.symbol:
            return None
        text = (self.roadmap.root / self.config.symbol).read_text("utf-8")
        box = re.search(r'viewBox="([^"]+)"', text)
        if not box:
            raise RoadmapError(f"{self.config.symbol} has no viewBox")
        return {
            "box": [float(v) for v in box[1].split()],
            "paths": re.findall(r'<path[^>]*\sd="([^"]+)"', text),
        }

    def _picture(self, name: str, alt: str = "", more: str = "") -> str:
        base = self.config.url.rstrip("/")
        return (
            f'<picture><source media="(prefers-color-scheme: dark)" srcset="{base}/{name}-dark.svg">'
            f'<img src="{base}/{name}-light.svg" alt="{html.escape(alt)}"{more}></picture>'
        )

    def _readme(self) -> str:
        card = self._picture("card", self.data["title"], ' width="100%"')
        link = f'<p align="center"><a href="{self.config.url.rstrip("/")}/">{card}</a></p>'
        return "\n\n".join([link, *map(self._readme_chapter, self.data["chapters"])])

    def _readme_chapter(self, chapter: dict[str, Any]) -> str:
        items = chapter["items"]
        count = _count(items)
        body = "\n".join(
            f"<p>{self._picture(f'state-{n}')} <b>{html.escape(label)}</b> <sub>{count[n]}</sub></p>\n<p>"
            + " ".join(f"<kbd>{html.escape(i['name'])}</kbd>" for i in items if i["level"] == n)
            + "</p>"
            for n, label in enumerate(self.data["labels"])
            if count[n]
        )
        return (
            f"<details>\n<summary><b>{html.escape(chapter['name'])}</b> &nbsp;<sub>{count[0]} of {len(items)} done"
            f"</sub><br>{self._picture(chapter['id'])}</summary>\n<br>\n{body}\n</details>"
        )
