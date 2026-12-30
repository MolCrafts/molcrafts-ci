# molcrafts-ci

[![CI](https://img.shields.io/github/actions/workflow/status/MolCrafts/molcrafts-ci/ci.yml?label=CI)](https://github.com/MolCrafts/molcrafts-ci/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/molcrafts-ci?label=PyPI)](https://pypi.org/project/molcrafts-ci/)
[![License](https://img.shields.io/badge/license-BSD--3--Clause-blue)](LICENSE)

Run the same checks locally and on GitHub. Each MolCrafts project declares
its checks once, selects a release of the shared runner and records results
on the [dashboard](site). A failing job should tell you what to rerun locally.

## Which checks run?

| When | What | Where |
| --- | --- | --- |
| Commit | The file hooks, on the staged files | Your machine |
| Push | The checks whose files changed, 5 minutes at most | Your machine |
| Pull request into `dev`, same repository | Nothing: the push already ran it | |
| Pull request into `dev`, from a fork | The push checks | GitHub, Linux |
| Pull request into `master` | Every check | GitHub, Linux |
| `master` | Every check, on Linux, then on macOS and Windows | GitHub |

`.github/ci.toml` lists the checks. See [the guide](docs/ci.md), which also says
how to move a repository to this scheme.

## Roadmap

`molci roadmap` keeps a repository's capability rows and draws them as a map for
the README and the manual. Agents add and mark rows with one command.
See [the roadmap guide](docs/roadmap.md).

## Installing molcrafts-ci

`molci` needs Python 3.12 or later, [uv](https://docs.astral.sh/uv/) and git.
Once per machine, then once per clone:

```bash
uv tool install "molcrafts-ci @ git+https://github.com/MolCrafts/molcrafts-ci@v1"
uvx pre-commit install
```

`v1` is a branch: `uv tool upgrade molcrafts-ci` brings the newest version, and
every repository follows it without a pin. An old commit of this repository keeps
working for whoever still names it.

## Building from source

```bash
git clone https://github.com/MolCrafts/molcrafts-ci.git
cd molcrafts-ci
uv sync --locked --extra dev
uv run --locked --extra dev pytest -q
uvx pre-commit install
```

The repository checks itself with its own [`.github/ci.toml`](.github/ci.toml):
`molci check` without arguments also builds and tests the dashboard and runs
its browser tests. The dashboard needs Node.js 22 and is built separately:

```bash
npm --prefix site ci
npm --prefix site test
npm --prefix site run dev
npm --prefix site run build
```

`dev` serves the dashboard over generated mock data at
`http://127.0.0.1:4174`, `dev:data` serves a local copy of the published
`data` branch, and the production build reads that branch at run time.
`MOLCI_SITE_HOST` and `MOLCI_SITE_PORT` override the address.

## What is in it

- **Checks**: `molci push`, `check`, `plan`, `partners`, `rust`
- **Releases**: `molci release-ready` requires a `v*` tag to equal the built version,
  to be on `master` and to have passed there; `molci nightly` renames and versions a
  nightly package
- **Snapshots**: `molci snapshot`, `validate-snapshot`, `ingest`, `report` turn JUnit
  XML, `cargo test` logs, coverage.py JSON and LCOV files into records on the `data`
  branch
- **Roadmap**: `molci roadmap`
- **Reusable workflows**: `ci.yml`, `python-release.yml`, `python-nightly.yml`
- **Actions**: `setup-molci`, `setup-python`, `setup-node`, `setup-rust`, `setup-wasm`,
  `report`, `submit`
- **Python interface**: `Manifest`, `Source`, `Tracking`, `Snapshot`, `SnapshotIndex`,
  `read_snapshot`, `write_snapshot`, `ingest_snapshot`
- **Dashboard** (`site`): tests, coverage, benchmarks and conformance of each project,
  with trends

## Documentation

- [`docs/ci.md`](docs/ci.md): When each check runs, and how to add one
- [`docs/roadmap.md`](docs/roadmap.md): The capability map
- [`docs/ui-packages.md`](docs/ui-packages.md): The user-interface packages
  vendored into the dashboard and how they are replaced
- [`src/molcrafts_ci/config.py`](src/molcrafts_ci/config.py): The reference of
  every key of `.github/ci.toml`
- [`actions`](actions): Each action documents its inputs and outputs in its
  `action.yml`
- [Issue tracker](https://github.com/MolCrafts/molcrafts-ci/issues)

## Directory organization

- [`src`](src): The Python packages `molcrafts_ci` and `molci`, the short import name
- [`actions`](actions): The composite GitHub Actions
- [`.github/workflows`](.github/workflows): The reusable workflows and this
  repository's own release workflow
- [`site`](site): The dashboard
- [`scripts`](scripts): Repository checks and the generator of the
  dashboard's mock data
- [`tests`](tests): Unit tests and workflow fixtures
- [`docs`](docs): Design notes

## Contributing

Changes are submitted as pull requests against the `dev` branch. A change reaches
the other repositories when `v1` moves, see [the guide](docs/ci.md).

## License

molcrafts-ci is distributed under the [BSD 3-Clause License](LICENSE).
