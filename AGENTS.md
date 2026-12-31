# MolCrafts CI

`molcrafts-ci` owns the shared GitHub Actions workflow (`@v1`), the `molci`
check/push/release CLI, and the dashboard site (`site/`).

## Branch and CI model

- `dev` is the integration branch. `pre-commit` checks the files of a commit;
  `pre-push` runs `molci push`: every check the push can break, to the end.
- Same-repository pull requests into `dev` skip cloud CI in `.github/workflows/ci.yml`
  (`result` stays skipped and satisfies branch protection). Any other pull request
  runs every check on Linux.
- `master` is the release branch. A push to it runs every check on Linux, then on
  macOS (`ports`), and publishes dashboard snapshots. Nothing is tested on Windows.
- `v1` moves only to a commit whose `result` passed: `gh workflow run ci.yml --ref dev`,
  then `git push origin origin/dev:v1`.

## Source

`src/molcrafts_ci`, one class per responsibility:

- `cli/`: one `Command` per subcommand; its arguments and what it prints
  or writes. A new subcommand is a class listed in `COMMANDS`.
- `config.py` `Config`: `.github/ci.toml`; `git.py` `Git`; `workspace.py`
  `Workspace`: the partners
- `run.py` `Runner`: runs checks; `push.py` `PrePush`: the hook;
  `passed.py` `Passed`: what need not run again; `hooks.py`: a repository's hooks
  are at least as strict as GitHub; `plan.py` `Plan`:
  the jobs of a CI run
- `release.py` `Release`, `nightly.py` `NightlyPackage`
- `results.py`: one `ResultFile` per format; `report.py` `Report`; `store.py`
  `SnapshotStore` and `SnapshotIndex`: the `data` branch
- `roadmap/`: `Roadmap` holds the rows, `Drawing` what readers see

`producers.py` and the names in `src/molci` are imported by other repositories.

## Checks

Run these before pushing or proposing changes:

- `uv run --locked --extra dev pytest -q`
- `uv run --locked --extra dev python scripts/check_repo.py`
- `uv run --locked --extra dev python scripts/actionlint.py -color` (when changing `.github/workflows/*` or `actions/*`)
- `npm --prefix site run check && npm --prefix site test && npm --prefix site run build` (when changing `site/`)
- Keep `requirements-runtime.txt` in sync with `uv.lock` (`uv export --locked --no-dev --no-hashes --no-emit-project --no-header --no-annotate > requirements-runtime.txt`).
