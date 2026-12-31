from __future__ import annotations

import pytest

from molcrafts_ci.producers import github_source


class TestGithubSource:
    def test_refuses_a_tracked_snapshot_without_a_commit(self, monkeypatch) -> None:
        monkeypatch.delenv("GITHUB_SHA", raising=False)
        with pytest.raises(ValueError, match="GITHUB_SHA"):
            github_source(require_commit=True)

    def test_reads_the_actions_environment(self, monkeypatch) -> None:
        monkeypatch.setenv("GITHUB_SHA", "abc123")
        monkeypatch.setenv("GITHUB_REPOSITORY", "MolCrafts/molrs")
        monkeypatch.setenv("GITHUB_RUN_ID", "42")
        source = github_source(require_commit=True)

        assert source.repository == "MolCrafts/molrs"
        assert source.commit == "abc123"
        assert source.workflow_run == 42
