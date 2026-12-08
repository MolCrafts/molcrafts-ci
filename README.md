# molcrafts-ci

[![CI](https://img.shields.io/github/actions/workflow/status/MolCrafts/molcrafts-ci/ci.yml?label=CI)](https://github.com/MolCrafts/molcrafts-ci/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/molcrafts-ci?label=PyPI)](https://pypi.org/project/molcrafts-ci/)
[![License](https://img.shields.io/badge/license-BSD--3--Clause-blue)](LICENSE)

molcrafts-ci is the continuous-integration system shared by the MolCrafts
repositories. It consists of `molci`, a command-line program that runs the
checks of a repository in its git hooks and on GitHub Actions; the reusable
workflows and composite actions that the repositories call; a snapshot format
in which test, coverage and benchmark results are recorded; and a dashboard
that displays the history of those snapshots. `molci` is written in Python and
distributed as the package `molcrafts-ci` (imported as `molci`); the dashboard
is a React application written in TypeScript.

A project that keeps its own CI scripts ends up with hooks that run one set of
commands and workflows that run another, with a copy of the same workflow
logic in every repository, and with builds that are tested against whichever
branch a neighbouring checkout happens to be on. molcrafts-ci is built so that
each check has one definition, held here. A repository supplies its source
tree and one file of pins, `.github/partners.env`; its hooks, its workflows
and the shared actions all resolve to the molcrafts-ci commit named there, and
the repositories it is built against are fetched at the commits named there.
The gate that passes before a push is then the gate that GitHub runs.

molcrafts-ci is in alpha. Gate registries and commands change between
revisions, which is why a repository pins a full commit and not a branch. Two
configuration forms are in use: a named profile, selected by `CI_PROFILE`, and
the older `.github/ci.toml`.

## Installing molcrafts-ci

`molci` needs Python 3.12 or later, [uv](https://docs.astral.sh/uv/) and git.
In a repository that pins molcrafts-ci, it is installed at the pinned commit
and the hooks are installed by `molci` itself:

```bash
uv tool install "molcrafts-ci @ git+https://github.com/MolCrafts/molcrafts-ci@$(sed -n 's/^CI_REF=//p' .github/partners.env)"
molci doctor --install-hooks
```

In a workflow, the `setup-molci` action puts the same commit's `molci` on
`PATH`:

```yaml
- uses: MolCrafts/molcrafts-ci/actions/setup-molci@<commit>
```

Tagged releases are published to PyPI as `molcrafts-ci`
(`pip install molcrafts-ci`). The newest release there is 0.2.0, which
precedes the profile commands; the source tree is at 0.3.0.

## Building from source

```bash
git clone https://github.com/MolCrafts/molcrafts-ci.git
cd molcrafts-ci
uv sync --locked --extra dev
uv run --locked --extra dev pytest -q
uv run --locked --extra dev molci check --stage pre-commit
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

## Example

A repository that uses a profile carries two files. `.github/partners.env`
names its profile, the molcrafts-ci commit and the commits of the repositories
it is built against; this is the file of molpy:

```ini
SELF=molrs
CI_PROFILE=rust-python
MOLREC_REPOSITORY=MolCrafts/molrec
MOLREC_REF=5707ec1d49d2049796ef46fb61c0775b986e753a
CI_REF=f545bed45f7b6314d81b926fdb7e819f040eeafd
```

`.pre-commit-config.yaml` takes both hooks from the same commit:

```yaml
default_install_hook_types: [pre-commit, pre-push]
repos:
  - repo: https://github.com/MolCrafts/molcrafts-ci
    rev: f545bed45f7b6314d81b926fdb7e819f040eeafd
    hooks:
      - id: molci-commit
      - id: molci-push
```

The gates are then run by name. Each command prints `RUN`, `PASS`, `CACHED` or
`FAIL` for every gate it selects, with the path of its log:

```bash
molci check            # the pre-commit gates
molci verify           # every gate required before a push
molci verify --full    # the same, ignoring cached results
molci explain python   # what `python` selects and what is already cached
molci run python       # one gate and the gates it depends on
```

## Capabilities

- `molci` in a repository with a profile
  - `doctor`: Checks the hooks, the pins and the tools of every gate and
    reports the cache location; `--install-hooks` installs the pre-commit and
    pre-push hooks
  - `check`: Runs the gates of the pre-commit stage
  - `verify`: Runs every pre-commit and pre-push gate that applies to the
    platform; `--full` ignores cached results
  - `run GATE`, `explain GATE`: Run, or report the selection for, one gate and
    its dependencies
  - `platform LANE`: Runs the gates of one platform lane, as the workflows do
  - `hook --stage`: The entry point of the two git hooks
  - `partners check`, `fetch`, `fetch-all`, `fetch-one`, `run --`: Verify,
    check out and build inside the pinned partner layout
  - `partners pin-ci SHA`: Moves `CI_REF` and every shared action and workflow
    reference to one commit
- `molci` in a repository with `.github/ci.toml`
  - `check`: Runs the named checks, or every check of a stage
  - `plan`: Emits the job matrix of a CI run
  - `partners`: Clones the repositories of the `[partners]` table
  - `rust`: Installs the pinned Rust toolchains and lists the cargo workspaces
  - `release-ready`: Requires a `v*` tag to equal the built version, to be on
    `master` and to have passed `ci`
  - `nightly`: Renames and versions the `[nightly]` package
- Gate execution
  - Gate graph: Stages `pre-commit`, `pre-push` and `measurement`,
    dependencies between gates, operating-system and architecture
    restrictions, and platform lanes
  - Result reuse: A gate is skipped only when a successful receipt matches its
    definition, the pins, the contents of its input files, its dependency
    gates, the platform, the tool versions, the environment, the cargo and uv
    configuration and the contents of the partner checkouts; receipts are not
    used on GitHub Actions
  - Artifacts: A wheel built by one gate is handed to the gates that test,
    type-check and document it; a reused gate whose success leaves workspace
    state behind (`restore` in the profile: the wheel installed in the
    project environment) rebuilds that state from its verified artifacts
  - Source integrity: A run is rejected when the source changes while it
    executes, and the pre-push hook requires a clean tree whose `HEAD` is the
    commit being pushed
  - Failure classes: source or test failure, cancelled, missing local tool,
    network or runner failure, dependency resolution failure
  - Delegated execution: `MOLCRAFTS_HOOK_RUNNER` names a command, such as a
    batch submitter, that runs the verification on another node
- Profiles
  - `rust-python`, for molpy: `workflows`, `fmt`, `ruff`, `os-cfg`,
    `partners`, `clippy`, `doc`, `test`, `ffi`, `cxx`, `capi`, `python`,
    `types`, `wasm`, `mrec`, `docs`, `package-crate`, `package-python`,
    `package-wasm`, and the measurement gates `measure-rust` and
    `measure-conformance`
  - `cpp-python`, for Atomiverse: `style`, `workflows`, `pins`, `partners`,
    `molpy-wheel`, `package`, `native-build`, `native`, `python`, `framework`,
    `docs`, and the measurement gates `hf-build`, `benchmark-hf`,
    `cuda-build`, `benchmark-report` and `cuda`
  - `molpack`: `workflows`, `fmt`, `ruff`, `hygiene`, `partners`, `locks`,
    `clippy`, `rust`, `molpy-wheel`, `molpack-wheel`, `python`, `types`,
    `docs`
  - `node-python`, for MolVis: `workflows`, `biome`, `guards`, `build`,
    `typecheck`, `js`, `vsc-ext`, `python`, `docs`
  - `node`, for molcrafts-ui: `workflows`, `build`, `typecheck`, `packages`
  - `python`: `workflows`, `lint`, `verify`
- Reusable workflows
  - `context.yml`: The first job of a workflow; decides what the run
    validates and publishes and emits the platform matrix of a profile
  - `ci.yml`: Runs the checks of `.github/ci.toml`, one job per check and
    platform, and one `result` job for branch rules
  - `python-release.yml`: Runs the release-stage checks, builds the sdist and
    wheel and verifies the tag
  - `python-nightly.yml`: Builds the nightly package from `dev`
- Actions
  - Decisions: `ci-context`, `validation-plan`, `validation-result`,
    `release-verify`
  - Policy: `check-workflows`, which checks a repository's workflows against
    the CI scheme: the `context` job, the `skip-pr` and `publish` conditions,
    the concurrency block, pinned action references, job names and the
    declared release targets
  - Setup: `setup-molci`, `setup-python`, `setup-node`, `setup-rust`,
    `setup-wasm`, `setup-cpp-python`, `setup-partners`
  - Results: `report`, which writes test counts and coverage to the job
    summary, and `submit`, which validates snapshots and publishes them
- Snapshots
  - Commands: `snapshot`, `validate-snapshot`, `ingest`, `report`
  - Inputs: JUnit XML or a `cargo test` log for the `tests` record;
    coverage.py JSON or an LCOV tracefile for the `coverage` record
  - Manifest: record, source commit and workflow run, producer, profile,
    tracking generation, and an observation identifier for benchmarks
  - Storage: An immutable JSON file per snapshot and an index, on the `data`
    branch of this repository
  - Python interface: `Manifest`, `Source`, `Tracking`, `Snapshot`,
    `SnapshotIndex`, `read_snapshot`, `write_snapshot`, `ingest_snapshot`
- Dashboard
  - Record tabs: tests, coverage, benchmark, regression, MolRec, conformance
  - Views: project list, project overview with trends, one snapshot with its
    commit, run, profile and producer, and an operations log
  - A dedicated view for the `atomiverse.scientific-benchmark/1` payload
  - Links of the form `#/<project>/<tab>?profile=&snapshot=`
  - Light and dark themes

## Documentation

- [`docs/local-first.md`](docs/local-first.md): The design of profile-based
  verification: gates, receipts, partner pins, hook transport and the hosted
  lanes
- [`docs/ui-packages.md`](docs/ui-packages.md): The user-interface packages
  vendored into the dashboard and how they are replaced
- [`src/molcrafts_ci/config.py`](src/molcrafts_ci/config.py): The reference of
  every key of `.github/ci.toml`
- [`actions`](actions): Each action documents its inputs and outputs in its
  `action.yml`
- [Issue tracker](https://github.com/MolCrafts/molcrafts-ci/issues)

## Directory organization

- [`src`](src): The Python packages `molcrafts_ci` (the command line, gate
  runner, partner resolver, snapshot model and the check implementations
  under `checks`) and `molci`, the short import name
- [`profiles`](profiles): The gate registries, one YAML file per profile
- [`actions`](actions): The composite GitHub Actions
- [`.github/workflows`](.github/workflows): The reusable workflows and this
  repository's own release workflow
- [`site`](site): The dashboard
- [`scripts`](scripts): Repository checks and the generator of the
  dashboard's mock data
- [`tests`](tests): Unit tests and workflow fixtures
- [`docs`](docs): Design notes

## Contributing

Changes are submitted as pull requests against the `dev` branch. The hooks in
`.pre-commit-config.yaml` run `molci check` for the pre-commit and pre-push
stages, and the `ci` workflow runs the same checks. A change to a profile,
workflow or action reaches a consuming repository only when that repository
moves its pin with `molci partners pin-ci`.

## License

molcrafts-ci is distributed under the [BSD 3-Clause License](LICENSE).
