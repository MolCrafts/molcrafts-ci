# molcrafts-ci

[![CI](https://img.shields.io/github/actions/workflow/status/MolCrafts/molcrafts-ci/ci.yml?label=CI)](https://github.com/MolCrafts/molcrafts-ci/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/molcrafts-ci?label=PyPI)](https://pypi.org/project/molcrafts-ci/)
[![License](https://img.shields.io/badge/license-BSD--3--Clause-blue)](LICENSE)

Run the same checks locally and on GitHub. Each MolCrafts project declares
its checks once, selects a release of the shared runner and records results
on the [dashboard](site). A failing job should tell you what to rerun locally.

## Choose a CI release

From a consumer checkout, use the new CLI after v0.3.0 is published.

```bash
molci partners pin-ci latest    # select the highest stable vX.Y.Z tag once
molci partners pin-ci v0.3.0    # or select an exact published version
molci partners pin-ci dev       # or the commit dev ends at now (a full commit works too)
git diff
```

The command updates shared workflow calls, composite actions, hooks,
`CI_REF`, existing uv sources and their `uv.lock` together. Review and commit
the diff; never edit one of these pins by hand.
An exact version stays in the files. Older commit pins still work while
repositories migrate. Keep source commits in build records and lockfiles
so every test result can be traced back to the code that ran.

## Which checks run?

For the reusable `ci.yml` workflow, `.github/ci.toml` defines the checks.

| Event | Checks on GitHub |
| --- | --- |
| Push to master, tag | Linux, then macOS and Windows |
| Pull request whose head passed the local hooks | None |
| Any other pull request, manual run | Linux |
| Push to dev or a feature branch of MolCrafts | None |
| Fork push | Linux, reused for pull requests within that fork |

The local hooks run every Linux check before a push and record the commits that
passed. See [local verification](docs/local-first.md).

Repositories using `CI_PROFILE` select their own platform lanes through
`context.yml`. Release verification still requires the exact tested source.

## Roadmap

`molci roadmap` keeps a repository's capability rows and draws them as a map for
the README and the manual. Agents add and mark rows with one command.
See [the roadmap guide](docs/roadmap.md).

## Installing molcrafts-ci

`molci` needs Python 3.12 or later, [uv](https://docs.astral.sh/uv/) and git.
In a repository that pins molcrafts-ci, it is installed at the selected release
and the hooks are installed by `molci` itself:

```bash
uv tool install "molcrafts-ci @ git+https://github.com/MolCrafts/molcrafts-ci@$(sed -n 's/^CI_REF=//p' .github/partners.env)"
molci doctor --install-hooks
```

In a workflow, the `setup-molci` action puts the same release's `molci` on
`PATH`:

```yaml
- uses: MolCrafts/molcrafts-ci/actions/setup-molci@v0.3.0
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
names the profile, CI version and partner revisions. For example, after v0.3.0 ships:

```ini
SELF=molrs
CI_PROFILE=rust-python
MOLREC_REPOSITORY=MolCrafts/molrec
MOLREC_REF=dev
CI_REF=v0.3.0
```

`.pre-commit-config.yaml` takes both hooks from the same release:

```yaml
default_install_hook_types: [pre-commit, pre-push]
repos:
  - repo: https://github.com/MolCrafts/molcrafts-ci
    rev: v0.3.0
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
  - `partners pin-ci VERSION`: Moves `CI_REF` and every shared action and workflow
    reference to one published version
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
