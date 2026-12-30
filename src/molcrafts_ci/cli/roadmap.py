"""`molci roadmap`: find, add and mark capability rows, and draw the roadmap."""

from __future__ import annotations

import json
from argparse import ArgumentParser, Namespace
from pathlib import Path
from typing import Any

from molcrafts_ci.cli.base import Command
from molcrafts_ci.roadmap import Drawing, Roadmap, RoadmapError


class RoadmapCommand(Command):
    name = "roadmap"
    help = "Find, add and mark capability rows, and draw the roadmap"

    def arguments(self, parser: ArgumentParser) -> None:
        verbs = parser.add_subparsers(dest="verb", required=True)
        find = verbs.add_parser("find", help="rows that match words, or all")
        find.add_argument("words", nargs="*")
        find.set_defaults(verb_run=self.find)

        add = verbs.add_parser("add", help="write an open row (an empty dot)")
        add.add_argument("name")
        add.add_argument("--chapter", required=True)
        add.add_argument("--section", default="")
        add.add_argument("--note", default="")
        add.add_argument("--new", action="store_true", help="although a similar row exists")
        add.set_defaults(verb_run=self.add)

        mark = verbs.add_parser("mark", help="change states, e.g. cpu=done cuda=partial")
        mark.add_argument("row", help="id or name")
        mark.add_argument("states", nargs="+", metavar="backend=done|partial|open")
        mark.add_argument("--evidence", default="", help="file or folder in this repository")
        mark.add_argument("--note", default="")
        mark.set_defaults(verb_run=self.mark)

        verify = verbs.add_parser(
            "verify", help="marks, duplicates and evidence links (for a commit hook)"
        )
        verify.set_defaults(verb_run=self.verify)

        render = verbs.add_parser("render", help="pictures and page, and the README part")
        render.add_argument("--out", type=Path)
        render.add_argument("--readme", type=Path)
        render.set_defaults(verb_run=self.render)
        for verb in verbs.choices.values():
            self.root(verb)

    def run(self, args: Namespace) -> int:
        return args.verb_run(Roadmap(args.root), args)

    @staticmethod
    def _print(record: dict[str, Any]) -> None:
        print(json.dumps(record, ensure_ascii=False))

    def find(self, roadmap: Roadmap, args: Namespace) -> int:
        found = roadmap.search(" ".join(args.words)) if args.words else roadmap.rows
        for row in found:
            self._print(row.record())
        return 0 if found else 1

    def add(self, roadmap: Roadmap, args: Namespace) -> int:
        row, added = roadmap.add(
            args.name, args.chapter, section=args.section, note=args.note, new=args.new
        )
        self._print({"added": added, **row.record()})
        return 0

    def mark(self, roadmap: Roadmap, args: Namespace) -> int:
        row = roadmap.mark(args.row, args.states, evidence=args.evidence, note=args.note)
        self._print(row.record())
        return 0

    def verify(self, roadmap: Roadmap, args: Namespace) -> int:
        problems = roadmap.problems()
        print("\n".join(problems) or f"{len(roadmap.rows)} rows are consistent")
        return 1 if problems else 0

    def render(self, roadmap: Roadmap, args: Namespace) -> int:
        if not (args.out or args.readme):
            raise RoadmapError("render needs --out or --readme")
        drawing = Drawing(roadmap)
        files = drawing.write_site(args.out) if args.out else 0
        files += drawing.write_readme(args.readme) if args.readme else 0
        print(f"{files} files")
        return 0
