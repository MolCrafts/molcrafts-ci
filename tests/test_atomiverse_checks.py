"""The Atomiverse ``pins`` gate."""

from __future__ import annotations

import importlib
from pathlib import Path

import pytest

CI_REF = "c" * 40


def _repository(root: Path, molpy_source: str) -> None:
    (root / ".github").mkdir(parents=True)
    (root / ".github/partners.env").write_text(
        f"MOLPY_REPOSITORY=MolCrafts/molpy\nMOLPY_REF={'a' * 40}\nCI_REF={CI_REF}\n"
    )
    (root / "rust-toolchain.toml").write_text('[toolchain]\nchannel = "1.95.0"\n')
    (root / "python/src/atomiverse").mkdir(parents=True)
    (root / "python/.python-version").write_text("3.12\n")
    (root / "python/src/atomiverse/__init__.py").write_text('__version__ = "1.2.3"\n')
    (root / "python/pyproject.toml").write_text(
        "[tool.uv.sources]\n"
        f"molcrafts-molpy = {molpy_source}\n"
        "molcrafts-ci = "
        f'{{ git = "https://github.com/MolCrafts/molcrafts-ci", rev = "{CI_REF}" }}\n'
    )
    (root / "CMakeLists.txt").write_text("project(Atomiverse VERSION 1.2.3)\n")
    (root / "Doxyfile").write_text("PROJECT_NUMBER = 1.2.3\n")


def _gate(root: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("MOLCI_ROOT", str(root))
    monkeypatch.delenv("GITHUB_REF_TYPE", raising=False)
    from molcrafts_ci.checks import atomiverse

    return importlib.reload(atomiverse).main


def test_pins_accepts_molpy_from_the_sibling_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _repository(tmp_path, '{ path = "../../molpy/molpy", editable = true }')
    assert _gate(tmp_path, monkeypatch)("pins") == 0


def test_pins_refuses_molpy_from_a_git_revision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _repository(
        tmp_path,
        '{ git = "https://github.com/MolCrafts/molpy", '
        f'rev = "{"a" * 40}", subdirectory = "molpy" }}',
    )
    with pytest.raises(ValueError, match="sibling"):
        _gate(tmp_path, monkeypatch)("pins")
