"""Regression checks for explicit dependency resolution and immutable fetches."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent / "src/molcrafts_ci"
SPEC = importlib.util.spec_from_file_location("partner_resolver", ROOT / "partners.py")
assert SPEC is not None and SPEC.loader is not None
partners = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = partners
SPEC.loader.exec_module(partners)
SHA = "a" * 40


def git(*args: str, cwd: Path) -> None:
    """Run git in cwd. A hook exports GIT_DIR for the repository being pushed."""
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    subprocess.run(["git", *args], cwd=cwd, check=True, env=env)


class ResolutionTests(unittest.TestCase):
    def test_pin_ci_updates_actions_workflows_and_manifest_together(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workflow = root / ".github/workflows/test.yml"
            workflow.parent.mkdir(parents=True)
            before = (
                "uses: MolCrafts/molcrafts-ci/.github/workflows/context.yml@master\n"
                "uses: MolCrafts/molcrafts-ci/actions/setup-python@master\n"
                "uses: actions/checkout@v7\n"
            )
            workflow.write_text(before)
            hook = root / ".pre-commit-config.yaml"
            hook.write_text(
                "repos:\n  - repo: https://github.com/MolCrafts/molcrafts-ci\n    rev: master\n"
            )
            pins = root / ".github/partners.env"
            pins.write_text("# preserved\nCI_REF=" + "b" * 40 + "\nMOLRS_REF=dev\n")
            with (
                patch.object(partners, "ROOT", root),
                patch.object(partners, "PINS", pins),
                patch.object(partners, "ls_remote", return_value=SHA),
            ):
                self.assertEqual(partners.main(["pin-ci", "v1.2.3"]), 0)
                self.assertIn("rev: v1.2.3", hook.read_text())
                self.assertEqual(workflow.read_text(), before.replace("@master", "@v1.2.3"))
                self.assertEqual(pins.read_text(), "# preserved\nCI_REF=v1.2.3\nMOLRS_REF=dev\n")
                self.assertEqual(partners.main(["pin-ci", "v1.2.3"]), 0)

    def test_pin_ci_refuses_an_unpublished_tag_before_writing(self):
        with (
            patch.object(partners, "ls_remote", return_value=None),
            self.assertRaises(SystemExit),
        ):
            partners.pin_ci("v1.2.3")

    def test_pin_ci_takes_a_commit_and_refreshes_only_an_existing_lock(self):
        import tempfile

        source = (
            'molcrafts-ci = { git = "https://github.com/MolCrafts/molcrafts-ci", rev = "%s" }\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifests = [root / name / "pyproject.toml" for name in ("locked", "unlocked")]
            for manifest in manifests:
                manifest.parent.mkdir()
                manifest.write_text("[tool.uv.sources]\n" + source % ("b" * 40))
            (root / "locked/uv.lock").write_text("version = 1\n")
            with (
                patch.object(partners, "ROOT", root),
                patch.object(partners, "PINS", root / "partners.env"),
                patch.object(partners, "tracked", return_value=manifests),
                patch.object(partners, "published", return_value=True),
                patch.object(partners, "ls_remote", return_value=SHA),
                patch.object(partners.subprocess, "run") as run,
            ):
                for version in (SHA, "dev"):  # the second finds every pin current
                    self.assertEqual(partners.pin_ci(version), 0)
            for manifest in manifests:
                self.assertIn(source % SHA, manifest.read_text())
            locked = ["uv", "--directory", str(root / "locked"), "lock"]
            self.assertEqual([call.args[0] for call in run.call_args_list], [locked, locked])

    def test_pin_ci_refuses_an_unpublished_commit(self):
        with patch.object(partners, "published", return_value=False), self.assertRaises(SystemExit):
            partners.pin_ci(SHA)

    def test_pin_ci_refuses_other_branches(self):
        with patch.object(partners, "ls_remote") as lookup, self.assertRaises(SystemExit):
            partners.pin_ci("master")
        lookup.assert_not_called()

    def test_latest_refuses_pre_profile_release(self):
        tags = subprocess.CompletedProcess([], 0, f"{SHA}\trefs/tags/v0.2.0\n")
        with patch.object(partners, "git", return_value=tags), self.assertRaises(SystemExit):
            partners.pin_ci("latest")

    def test_latest_writes_highest_stable_version(self):
        import tempfile

        tags = "".join(
            f"{SHA}\trefs/tags/{tag}\n" for tag in ["v0.9.9", "v0.12.0", "v1.0.0-rc1", "v2"]
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pins = root / "partners.env"
            pins.write_text("CI_REF=dev\n")
            with (
                patch.object(partners, "ROOT", root),
                patch.object(partners, "PINS", pins),
                patch.object(partners, "tracked", return_value=[]),
                patch.object(
                    partners, "git", return_value=subprocess.CompletedProcess([], 0, tags)
                ),
            ):
                partners.pin_ci("latest")
                self.assertEqual(pins.read_text(), "CI_REF=v0.12.0\n")

    def test_declared_branch_is_not_overridden_by_master_or_a_sibling(self):
        with patch.object(partners, "ls_remote", return_value=SHA) as remote:
            source = partners.resolve("DEP", "MolCrafts/dep", "dev")
        self.assertEqual(source.commit, SHA)
        self.assertEqual(source.ref, "refs/heads/dev")
        remote.assert_called_once_with("https://github.com/MolCrafts/dep.git", "refs/heads/dev")

    def test_sha_needs_no_branch_lookup(self):
        with patch.object(partners, "ls_remote") as remote:
            source = partners.resolve("DEP", "MolCrafts/dep", SHA)
        remote.assert_not_called()
        self.assertEqual(source.ref, SHA)

    def test_fetch_uses_resolved_sha_even_if_branch_moves(self):
        import tempfile

        calls = []

        def git(*args, **kwargs):
            calls.append(args)
            return subprocess.CompletedProcess(args, 0, SHA + "\n", "")

        source = partners.Source(
            "MolCrafts/dep",
            "https://github.com/MolCrafts/dep.git",
            "refs/heads/dev",
            SHA,
            "test",
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(partners, "git", side_effect=git),
        ):
            partners.fetch("DEP", source, Path(tmp) / "dep")
        self.assertIn(("fetch", "-q", "--depth=1", source.url, SHA), calls)
        self.assertNotIn(("fetch", "-q", "--depth=1", source.url, source.ref), calls)

    def test_checkout_mismatch_fails(self):
        import tempfile

        def git(*args, **kwargs):
            return subprocess.CompletedProcess(args, 0, "b" * 40 + "\n", "")

        source = partners.Source(
            "MolCrafts/dep", "https://github.com/MolCrafts/dep.git", SHA, SHA, "test"
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(partners, "git", side_effect=git),
            self.assertRaises(SystemExit),
        ):
            partners.fetch("DEP", source, Path(tmp) / "dep")

    def test_workflows_cannot_use_a_different_resolver_revision(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            workflows = root / ".github/workflows"
            workflows.mkdir(parents=True)
            (workflows / "test.yml").write_text(
                "uses: MolCrafts/molcrafts-ci/actions/setup-partners@master\n",
                encoding="utf-8",
            )
            with (
                patch.object(partners, "ROOT", root),
                patch.object(partners, "resolved", return_value={}),
                patch.object(partners, "path_deps", return_value=[]),
                patch.object(partners, "load", return_value={"CI_REF": SHA}),
            ):
                self.assertEqual(partners.check(), 1)
                (workflows / "test.yml").write_text(
                    f"uses: MolCrafts/molcrafts-ci/actions/setup-partners@{SHA}\n",
                    encoding="utf-8",
                )
                self.assertEqual(partners.check(), 0)

    def test_cached_layout_checks_copied_path_dependencies(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            source, cached = Path(tmp) / "source", Path(tmp) / "cached"
            source.mkdir()
            cached.mkdir()
            git("init", "-q", cwd=source)
            manifest = '[tool.uv.sources]\ndep = {path = "../missing"}\n'
            (source / "pyproject.toml").write_text(manifest, encoding="utf-8")
            git("add", "pyproject.toml", cwd=source)
            (cached / "pyproject.toml").write_text(manifest, encoding="utf-8")
            with (
                patch.object(partners, "ROOT", cached),
                patch.object(partners, "resolved", return_value={}),
                patch.object(partners, "load", return_value={}),
                patch.dict(partners.os.environ, PARTNERS_SOURCE=str(source)),
            ):
                self.assertEqual(partners.check(), 1)

    def test_layout_reuses_build_state_between_runs(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            source = home / "source"
            source.mkdir()
            git("init", "-q", cwd=source)
            with (
                patch.object(partners, "ROOT", source),
                patch.object(partners, "load", return_value={"SELF": "example"}),
                patch.object(partners, "resolved", return_value={}),
                patch.object(partners.Path, "home", return_value=home),
                patch.dict(partners.os.environ),
            ):
                partners.os.environ.pop("MOLCRAFTS_PARTNER_CACHE", None)
                make = (
                    "from pathlib import Path; Path('.venv').mkdir(); Path('.venv/marker').touch()"
                )
                check = "from pathlib import Path; assert Path('.venv/marker').exists()"
                self.assertEqual(partners.run([sys.executable, "-c", make]), 0)
                self.assertEqual(partners.run([sys.executable, "-c", check]), 0)


if __name__ == "__main__":
    unittest.main()
