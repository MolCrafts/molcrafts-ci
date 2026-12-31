# Checks

What GitHub would call broken does not leave your machine: a push runs every check
it can break, to the end. GitHub repeats them on Linux and macOS. Nothing is tested
on Windows.

| When | What runs | Where |
| --- | --- | --- |
| commit | formatters and linters on the staged files | here, seconds |
| push | every check whose `paths` changed, with every Python | here |
| pull request into dev, same repository | nothing: the push ran it | |
| any other pull request | every check | GitHub, Linux |
| push to master | every check | GitHub, Linux, then macOS |

A repository has three files for this.

`.github/workflows/test.yml`, the same everywhere:

```yaml
name: test
on:
  push:
    branches: [master]
  pull_request:
    branches: [dev, master]
  workflow_dispatch:
permissions:
  contents: read
jobs:
  test:
    uses: MolCrafts/molcrafts-ci/.github/workflows/ci.yml@v1
    secrets: inherit
```

`.github/ci.toml`, what to check. Every key is described at the top of
[config.py](../src/molcrafts_ci/config.py):

```toml
[tools]
python = "3.12"

[check.test]
paths = ["src/*", "tests/*", "pyproject.toml", "uv.lock"]
os = ["linux", "macos"]
run = "uv run --locked pytest"

[check.docs]
paths = ["docs/*", "src/*"]
run = "uv run --locked mkdocs build --strict"

[check.lint]
run = "uvx pre-commit run --all-files"
```

GitHub installs Python, Node, pnpm, Rust, Go and the wasm tools that `[tools]` or a check
names. A `setup` script builds what the check needs; it installs none of them.

`.pre-commit-config.yaml`, the commit hooks, and `molci push` as the last one:

```yaml
default_install_hook_types: [pre-commit, pre-push]
default_stages: [pre-commit, pre-push]
repos:
  # ... formatters and linters ...
  - repo: local
    hooks:
      - id: molci
        name: molci push
        entry: molci push
        language: system
        pass_filenames: false
        always_run: true
        verbose: true
        stages: [pre-push]
```

Set up a machine once with
`uv tool install "molcrafts-ci @ git+https://github.com/MolCrafts/molcrafts-ci@v1"`,
and a clone once with `uvx pre-commit install`. Worktrees share the hooks.

`v1` is a branch: a change here reaches every repository when it is moved. A rule
lets it move only to a commit whose `result` passed, so test dev first:
`gh workflow run ci.yml --ref dev`, then `git push origin origin/dev:v1`.

GitHub refuses a repository whose hooks are weaker: without `molci push` at
`pre-push`, or without a check that runs `pre-commit run --all-files`.

## The push hook

- A check that fails, runs longer than its `timeout` or needs a tool this machine
  lacks stops the push. Its last lines are printed; all output is in
  `molci/<check>.log` in the git directory. `molci check <name>` repeats it.
- A changed file that no check names in `paths` runs all of them.
- A check that passed is not repeated until a file, its command or a partner
  changes. After a long run the server may have closed the connection: push again.
  `molci check` counts too, so a long check can run before the push.
- `github-only = "<reason>"` leaves a check to GitHub. It is for what this machine
  cannot run, such as Docker, not for what is slow.
- Worktrees never wait for each other. cargo, uv and ccache reuse what they built.

## When master is red

`molci push` prints the link of the failed run. Fix it on dev before other work.
A release needs a green run of exactly its commit (`molci release-ready`).

`test / result` is the check that branch rules require. On a pull request into dev
from the same repository it is a skipped job, which GitHub counts as passed. On one
into master it is the result of every check on Linux.

## Partners

`[partners]` names repositories to check out next to this one, by version:
`mollog = "MolCrafts/mollog@v1.3.1"`. `molci partners` fetches the missing ones,
and so does a push; an existing checkout is used as it is.

For work that is not released yet, tag the partner's `dev` commit with the coming
version and a number, without the `v`, which would start a release:
`git tag 0.20.1-dev.1 && git push origin 0.20.1-dev.1`. Never move such a tag; make
the next one. A branch (`@dev`) is for data that is always wanted at its newest, and
a commit works too.

## Releases

`release.yml` runs on a `v*` tag; started by hand it is a dry run. A Python package
calls [python-release.yml](../.github/workflows/python-release.yml) and uploads its
`dist` artifact, as [release.yml](../.github/workflows/release.yml) here does. Any
other repository starts with a job that every upload needs:

```yaml
  guard:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      actions: read
    steps:
      - uses: actions/checkout@v7.0.1
        with:
          fetch-depth: 0
      - uses: MolCrafts/molcrafts-ci/actions/setup-molci@v1
      - env:
          GITHUB_TOKEN: ${{ github.token }}
        run: molci release-ready --version-file pyproject.toml
```

An upload job has `if: github.event_name == 'push' && github.repository_owner == 'MolCrafts'`,
so that a dry run started on a tag uploads nothing either.
