"""The promise that what fails on GitHub fails before the push, kept by every repository."""

from __future__ import annotations

from pathlib import Path

import yaml

from molcrafts_ci.config import Config

HOOKS = ".pre-commit-config.yaml"
ALL_FILES = "pre-commit run --all-files"


class HookError(ValueError):
    """A repository whose hooks check less than GitHub does."""


def require_hooks(root: Path, config: Config) -> None:
    """Fail unless a push from ROOT runs the checks, and the checks run the commit hooks."""
    path = root / HOOKS
    if not path.is_file():
        raise HookError(f"{HOOKS} is missing; docs/ci.md of molcrafts-ci has one to copy")
    data = yaml.safe_load(path.read_text("utf-8")) or {}
    hooks = [hook for repo in data.get("repos", []) for hook in repo.get("hooks", [])]
    if not any(_is_push(hook) for hook in hooks):
        raise HookError(f"{HOOKS}: no hook runs `molci push` at the stage pre-push")
    installed = data.get("default_install_hook_types", ["pre-commit"])
    if not {"pre-commit", "pre-push"} <= set(installed):
        raise HookError(f"{HOOKS}: default_install_hook_types needs pre-commit and pre-push")
    if not any(ALL_FILES in command for check in config.checks for command in check.run):
        raise HookError(f"{config.path}: no check runs `{ALL_FILES}`")


def _is_push(hook: dict) -> bool:
    return str(hook.get("entry")).endswith("molci push") and "pre-push" in hook.get("stages", [])
