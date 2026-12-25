# Local-first validation

MolCrafts CI owns the `rust-python`, `cpp-python` and `molpack` gate registries and checks.
Consumers supply their source tree, `.github/partners.env`, one
`.pre-commit-config.yaml` and platform/release workflows. There are no
consumer-side launchers or CI shell scripts.

The `molpack` profile covers the Rust library/CLI and its Python binding. Its
Rust gate checks CLI compilation without dev dependencies as well as unit tests,
doctests and feature combinations. It builds one non-editable molpy wheel and
one molpack wheel from the same pinned source/compiler, then reuses them for
Python tests, typing and documentation. Local verification refuses a mismatched
or dirty sibling checkout rather than moving it. Hooks and hosted lanes use
this same registry; a fork push does not duplicate upstream PR validation.

The C++/Python profile serves Atomiverse. It calls Atomiverse's existing public
configuration and wheel-command APIs, builds one wheel per project and verifies
the pinned MolPy source used by both Rust/CXX and Python. Dependency repositories
are content-hashed and must remain unchanged throughout verification. CMake test
binaries and build caches are checked alongside wheel artifacts, so a deleted
build tree invalidates its producer. CPU model/instruction flags are part of the
compiler-cache identity for `-march=native`. Windows verifies the supported pure
Python delivery; CUDA stays an explicit aarch64 GH200 gate, never an untrusted
self-hosted PR job. Atomiverse owns integration verification in PRs and master
pushes, avoiding a second matrix after a dev merge. Scientific campaigns remain
independent of ordinary verification and keep build attestations and failures.
Content-addressed ccache objects are stored separately from dependency/build
snapshots, so updating a CI pin can retain unchanged C++ compilation outputs.
Atomiverse's development mirror is not in the upstream GitHub fork network;
its upstream PRs all receive independent native validation.

Pre-commit installs the single remote repository at an immutable commit and
reuses its managed environment. Both hook stages execute the same `molci`
entry point. Install with `molci doctor --install-hooks`; the push transport
preserves all Git refs before pre-commit reads stdin. A pushed source snapshot
must match HEAD and be clean. Distinct source snapshots require separate
clean worktrees/pushes. Doctor checks tools, both hooks, pins, cache and runner.

Commands: `molci check`, `molci verify`, `molci verify --full`, `molci run GATE`
and `molci explain GATE`. Every applicable native gate is required before push.
Only successful results with matching source, dependency artifacts, tools,
platform, environment and configuration are reused. Unknown paths invalidate
all gates. OS locks protect shared build artifacts: runs in different worktrees,
or in one checkout with their own `CARGO_TARGET_DIR` and
`UV_PROJECT_ENVIRONMENT`, work side by side, and a gate they share runs once:
where a build happens is no part of its key. Full
verification and GitHub ignore success receipts. One tested wheel supplies typing, conformance,
documentation and package checks. Python dependencies share `molpy/uv.lock`.

`MOLCRAFTS_HOOK_RUNNER` must finish validation synchronously on the exact
submitted snapshot. The execution node resolves the pinned CI implementation,
computes its own environment keys and writes a completed receipt. Submission
alone is not validation. Real Slurm integration must be exercised on the site.

The local hooks test on Linux; GitHub tests what they cannot.

| When | Local hooks | GitHub |
| --- | --- | --- |
| commit, push | every Linux check | nothing |
| pull request with a record | | `context` and `result`, seconds |
| pull request without one | | every Linux check |
| push to dev | | nothing |
| push to master | | Linux, then macOS and Windows |

The record is `refs/molci/<commit>`. The last pre-push hook, `molci-verified`,
pushes it when every hook before it passed (`fail_fast: true`), nothing was
skipped with `SKIP`, the tree is clean and the pushed commit is checked out. A
fork, Dependabot, a clone without hooks and `git push --no-verify` leave no
record, so GitHub tests those pull requests itself. `test / result` stays the
required check in every case.

```yaml
default_install_hook_types: [pre-commit, pre-push]
fail_fast: true
repos:
  # ... the hooks that test ...
  - repo: https://github.com/MolCrafts/molcrafts-ci
    rev: <CI_REF>
    hooks:
      - id: molci-verified   # last
```

On master, macOS and Windows are a second job, `ports`, that starts only after
every Linux job passed; when Linux fails they are skipped and `test / result` is
red. The `order` rule of `check-workflows` holds every repository to this;
nightly and release builds keep the same order. The two jobs share their steps
through a YAML anchor (`steps: &steps`, `steps: *steps`).

Release evidence must come from the exact upstream master commit and one
successful workflow attempt. Untrusted tests use hosted runners and read-only
permissions. Weekly measurements and explicitly requested package publication
are separate; all artifacts use one immutable source commit.

Publish a CI release first, then use `molci partners pin-ci latest` to update
consumer hooks, Actions and the locked CI dependency together. Run full native
verification and negative/cache tests before the normal fork-to-upstream PR.
Keep branch protection on `test / result`. Measure timing and runner minutes
before claiming improvements. Follow the consumer's approval rules for pushes.
