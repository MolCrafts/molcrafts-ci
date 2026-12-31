"""`molci roadmap`: rows stay one line, done needs evidence, drawings follow the rows."""

import json
import re

import pytest

from molcrafts_ci import cli
from molcrafts_ci.roadmap.drawing import Theme, arrange

CHAPTER = """# Charges

## 1. Atomic charges

| Capability | CPU | CUDA | Notes |
| ---------- | :-: | :--: | ----- |
| Mulliken | ✓ | ✓ | |
| NPA / Hirshfeld / RESP | ○ | ○ | a \\| b |
| CM5 | — | — | not a capability here |

<!-- made:start -->
| Capability | CPU | CUDA | Notes |
| --- | --- | --- | --- |
| Lowdin | ◐ | ○ | generated |
<!-- made:end -->

## 2. Solvent

| Capability | CPU | CUDA | Notes |
| --- | --- | --- | --- |
| Born <GB> | ✓ | ○ | |
"""


@pytest.fixture
def repo(tmp_path):
    folder = tmp_path / "docs/roadmap"
    folder.mkdir(parents=True)
    (folder / "charges.md").write_text(CHAPTER, encoding="utf-8")
    (folder / "roadmap.toml").write_text(
        'title = "Demo roadmap"\nurl = "https://example.org/map"\n', encoding="utf-8"
    )
    (tmp_path / "proof").mkdir()
    return tmp_path


def run(repo, *args):
    return cli.main(["roadmap", *args, "--root", str(repo)])


def chapter(repo):
    return (repo / "docs/roadmap/charges.md").read_text("utf-8")


def test_add_writes_one_open_line_and_only_once(repo, capsys):
    add = ("add", "DDEC6 charges", "--chapter", "charges", "--section", "atomic")
    assert run(repo, *add) == 0
    first = chapter(repo)
    assert run(repo, *add) == 0
    records = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [r["added"] for r in records] == [True, False]
    assert chapter(repo) == first
    assert set(first.split("\n")) - set(CHAPTER.split("\n")) == {"| DDEC6 charges | ○ | ○ |  |"}


@pytest.mark.parametrize("name", ["Mullikens", "Hirshfeld charges"])
def test_add_stops_at_a_similar_row(repo, capsys, name):
    assert run(repo, "add", name, "--chapter", "charges", "--section", "atomic") == 2
    assert "--new" in capsys.readouterr().err
    assert chapter(repo) == CHAPTER


def test_add_asks_for_the_section(repo, capsys):
    assert run(repo, "add", "Voronoi", "--chapter", "charges") == 2
    assert "Atomic charges; Solvent" in capsys.readouterr().err


def test_mark_needs_evidence_and_links_it(repo, capsys):
    assert run(repo, "mark", "Born <GB>", "cuda=done") == 2
    assert run(repo, "mark", "Born <GB>", "cuda=done", "--evidence", "nowhere") == 2
    assert chapter(repo) == CHAPTER
    assert run(repo, "mark", "Born <GB>", "cuda=done", "--evidence", "proof") == 0
    assert "| Born <GB> | ✓ | ✓ | [evidence](../../proof) |" in chapter(repo)
    assert run(repo, "verify") == 0


def test_mark_keeps_the_other_cells(repo):
    assert run(repo, "mark", "charges/npa-hirshfeld-resp", "cpu=partial", "--note", "only NPA") == 0
    assert "| NPA / Hirshfeld / RESP | ◐ | ○ | a \\| b only NPA |" in chapter(repo)


@pytest.mark.parametrize(
    "args", [("Mulliken", "cpu=open"), ("Lowdin", "cpu=partial"), ("Mulliken", "gpu=done")]
)
def test_mark_refuses(repo, args):
    assert run(repo, "mark", *args) == 2
    assert chapter(repo) == CHAPTER


def test_verify_reports_duplicates_and_unknown_marks(repo, capsys):
    path = repo / "docs/roadmap/charges.md"
    path.write_text(CHAPTER + "| born GB | yes | ○ | |\n", encoding="utf-8")
    assert run(repo, "verify") == 1
    said = capsys.readouterr().out
    assert "there twice" in said and "'yes'" in said


def test_render_refuses_to_leave_out_a_row(repo, capsys):
    path = repo / "docs/roadmap/charges.md"
    path.write_text(CHAPTER + "| PPPM | yes | ○ | |\n", encoding="utf-8")
    assert run(repo, "render", "--out", str(repo / "out")) == 2
    assert "'yes'" in capsys.readouterr().err
    assert not (repo / "out").exists()


def test_render_refuses_a_roadmap_without_rows(repo, capsys):
    """Columns that no table has would publish an empty map and empty the README part."""
    (repo / "docs/roadmap/roadmap.toml").write_text(
        'url = "https://example.org/map"\ncolumns = ["CPU", "GPU"]\n', encoding="utf-8"
    )
    readme = repo / "README.md"
    text = "<!-- roadmap:start -->\npublished\n<!-- roadmap:end -->\n"
    readme.write_text(text, encoding="utf-8")
    assert run(repo, "render", "--out", str(repo / "out"), "--readme", str(readme)) == 2
    assert "no rows under CPU and GPU" in capsys.readouterr().err
    assert readme.read_text("utf-8") == text
    assert not (repo / "out").exists()


@pytest.mark.parametrize("evidence", ["..", ".", "/", "proof/../../"])
def test_evidence_is_inside_the_repository(repo, capsys, evidence):
    assert run(repo, "mark", "Born <GB>", "cuda=done", "--evidence", evidence) == 2
    assert "inside this repository" in capsys.readouterr().err
    assert chapter(repo) == CHAPTER


def test_a_row_with_a_bare_bar_counts_and_is_reported(repo, capsys):
    path = repo / "docs/roadmap/charges.md"
    path.write_text(CHAPTER + "| PPPM | ✓ | ✓ | |F| within 1e-5 |\n", encoding="utf-8")
    assert run(repo, "find", "PPPM") == 0
    assert run(repo, "verify") == 1
    assert "as \\|" in capsys.readouterr().out
    assert run(repo, "mark", "PPPM", "cpu=done", "--evidence", "proof") == 2


def test_render_draws_every_row_and_fills_the_readme(repo):
    readme = repo / "README.md"
    readme.write_text(
        "top\n<!-- roadmap:start -->\nold\n<!-- roadmap:end -->\nend\n", encoding="utf-8"
    )
    assert run(repo, "render", "--out", str(repo / "out"), "--readme", str(readme)) == 0
    data = json.loads((repo / "out/roadmap.json").read_text("utf-8"))
    levels = {i["name"]: i["level"] for c in data["chapters"] for i in c["items"]}
    assert levels == {"Mulliken": 0, "Born <GB>": 1, "Lowdin": 2, "NPA / Hirshfeld / RESP": 3}
    assert (repo / "out/card-dark.svg").read_text("utf-8").count('r="6"') == 4
    text = readme.read_text("utf-8")
    assert text.startswith("top\n") and text.endswith("\nend\n") and "old" not in text
    assert "<kbd>Born &lt;GB&gt;</kbd>" in text and "https://example.org/map/card-dark.svg" in text


def test_the_flower_stays_on_its_card_and_no_name_covers_a_dot():
    # The sizes of the chapters of Atomiverse, where a fixed scale cut off the longest petals.
    sizes = (93, 35, 49, 59, 136, 29, 79, 37, 24, 5, 42, 51, 17)
    chapters = [
        {"name": f"Chapter number {i}", "items": [{"level": 0} for _ in range(size)]}
        for i, size in enumerate(sizes)
    ]
    data = {
        "title": "T",
        "labels": ["A", "B", "C", "D"],
        "symbol": None,
        "box": arrange(chapters),
        "chapters": chapters,
    }
    card = Theme.light("#082E85").card(data)
    x, y, scale = map(
        float, re.search(r"translate\(([\d.-]+),([\d.-]+)\) scale\(([\d.]+)\)", card).groups()
    )
    left, top, width, height = data["box"]
    dots = [item["at"] for chapter in chapters for item in chapter["items"]]
    assert len({tuple(dot) for dot in dots}) == sum(sizes)
    assert all(
        left <= a - 6 and a + 6 <= left + width and top <= b - 6 and b + 6 <= top + height
        for a, b in dots
    )
    assert x + scale * left > 340 and x + scale * (left + width) < 880
    assert y + scale * top > 0 and y + scale * (top + height) < 440
    for chapter in chapters:
        begin, base, side = chapter["label"]
        wide = 0.6 * 19 * len(chapter["name"])
        begin -= {"start": 0, "middle": wide / 2, "end": wide}[side]
        assert not [a for a, b in dots if begin < a < begin + wide and base - 15 < b < base + 5]


def test_every_line_of_dots_has_one_size():
    pictures = [Theme.dark("#082E85").strip([0] * count) for count in (1, 79, 80, 400)]
    assert {re.search(r'width="(\d+)"', picture)[1] for picture in pictures} == {"830"}
    assert [re.search(r'height="(\d+)"', picture)[1] for picture in pictures] == [
        "11",
        "11",
        "21",
        "63",
    ]
