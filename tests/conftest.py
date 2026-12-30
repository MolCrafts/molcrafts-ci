from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def no_python_from_outside(monkeypatch) -> None:
    """`molci check` runs these tests with UV_PYTHON set, which a check inherits."""
    monkeypatch.delenv("UV_PYTHON", raising=False)
