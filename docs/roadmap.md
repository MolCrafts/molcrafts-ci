# Roadmap

The rows of `docs/roadmap/*.md` say what a project can do on each backend:
`| Capability | CPU | CUDA | Notes |`, with ✓ (done), ◐ (partial) or ○ (open).
They are the only source. The map, the README part and the page are drawn from them.

## For agents

Copy this into the repository's `AGENTS.md`:

```text
Roadmap: change it with `molci roadmap`, never by hand and never by drawing.
- Found a gap (census, research, review)? `molci roadmap add "<name>" --chapter <file> --section <words>` writes an empty dot.
  It stops when a similar row exists: use that row.
- Code, tests and docs of a capability are finished? In the same commit,
  `molci roadmap mark <id> cpu=done cuda=partial --evidence <regression folder>`.
- `molci roadmap find <words>` prints ids and states. `molci roadmap verify` runs in the commit hook.
- Do not commit rendered files on a feature branch.
```

| Command | Result |
| --- | --- |
| `find [words]` | One JSON object per row: id, states, section, file and line. Exit 1 when nothing matches |
| `add` | One new line with an open state for each backend. Running it again changes nothing |
| `mark` | Changes only the named states. Exit 2 with the reason when something is missing |
| `verify` | Unknown marks, rows that are there twice, evidence links that lead nowhere |
| `render` | `--out DIR` for pictures and page, `--readme FILE` for the README part |

Three rules are enforced:

- `done` needs `--evidence`, a file or folder that exists in the repository. The row links to it.
- A state that goes down needs `--note` with the reason.
- Rows between generator marks (`<!-- name:start -->`) change only through their generator.

A new row goes beside the most similar one, so branches that work side by side seldom touch
neighbouring lines.

## For readers

Render in the job that builds the manual, after the site is built:

```bash
molci roadmap render --out site/map
```

- **Page:** `site/map/index.html`.
- **Manual:** `<script type="module" src="/map/roadmap.js"></script>` and
  `<molcrafts-roadmap src="/map/roadmap.json"></molcrafts-roadmap>`. Add `full` for the
  search field and the list of each chapter.
- **README:** put `<!-- roadmap:start -->` and `<!-- roadmap:end -->` on two lines and run
  `molci roadmap render --readme README.md` on the integration branch. GitHub removes scripts,
  so this part is a picture and native `<details>` blocks. The pictures come from `url`, so
  they follow each deployment without a commit.

`docs/roadmap/roadmap.toml` is optional:

```toml
title = "Atomiverse roadmap"
url = "https://molcrafts.github.io/Atomiverse/map"  # where --out is served
color = "#082E85"
symbol = "docs/assets/brand/atomiverse-symbol.svg"
columns = ["CPU", "CUDA"]                           # the state columns

[chapters]                                          # order and short names
dft = "DFT"
post-hf = "Post-HF"
```
