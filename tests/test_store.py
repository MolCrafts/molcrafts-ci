from __future__ import annotations

import pytest

from molcrafts_ci.manifest import Manifest, Source, Tracking
from molcrafts_ci.snapshot import Snapshot
from molcrafts_ci.store import SnapshotIndex, SnapshotStore


def make_snapshot(
    *,
    tracked: bool = True,
    commit: str = "abc123def456789",
    observation: str = "campaign-one",
    record: str = "benchmark",
) -> Snapshot:
    return Snapshot(
        manifest=Manifest(
            record=record,
            observation_id=observation if record == "benchmark" else None,
            source=Source(repository="MolCrafts/molpy", commit=commit),
            producer="pytest-benchmark",
            profile="linux-x86_64",
            tracking=Tracking(enabled=tracked, generation=1),
        ),
        payload={"metrics": {"mean_ns": 12.5}},
    )


class TestIngestSnapshot:
    def test_rejects_a_second_ingest_by_default(self, tmp_path) -> None:
        snap = make_snapshot()
        SnapshotStore(tmp_path).ingest("molpy", snap)
        with pytest.raises(FileExistsError):
            SnapshotStore(tmp_path).ingest("molpy", snap)

    def test_skip_makes_a_repeated_ingest_a_no_op(self, tmp_path) -> None:
        """
        The submit action re-runs the ingest on every push attempt, so a
        duplicate must converge rather than append a second history entry.
        """
        snap = make_snapshot()
        first = SnapshotStore(tmp_path).ingest("molpy", snap)
        again = SnapshotStore(tmp_path).ingest("molpy", snap, if_exists="skip")

        assert again == first
        entries = list(SnapshotIndex(tmp_path).entries("molpy", "benchmark"))
        assert len(entries) == 1

    def test_skip_still_ingests_a_new_snapshot(self, tmp_path) -> None:
        SnapshotStore(tmp_path).ingest("molpy", make_snapshot(), if_exists="skip")
        SnapshotStore(tmp_path).ingest(
            "molpy",
            make_snapshot(commit="fed987", observation="campaign-two"),
            if_exists="skip",
        )

        assert len(list(SnapshotIndex(tmp_path).entries("molpy", "benchmark"))) == 2

    def test_refuses_an_untracked_snapshot(self, tmp_path) -> None:
        with pytest.raises(ValueError, match="tracking.enabled is false"):
            SnapshotStore(tmp_path).ingest("molpy", make_snapshot(tracked=False))

    def test_recovery_indexes_the_stored_observation(self, tmp_path) -> None:
        original = make_snapshot(record="tests")
        original.manifest.source.workflow_run = 1
        original.manifest.source.timestamp = "2026-01-01T00:00:00Z"
        path = SnapshotStore(tmp_path).write("molpy", original)
        rerun = make_snapshot(record="tests")
        rerun.manifest.source.workflow_run = 2
        rerun.manifest.source.timestamp = "2026-01-02T00:00:00Z"
        rerun.payload = {"different": True}

        SnapshotStore(tmp_path).ingest("molpy", rerun, if_exists="skip")

        (entry,) = SnapshotIndex(tmp_path).entries("molpy", "tests")
        assert entry["workflow_run"] == 1
        assert entry["timestamp"] == original.manifest.source.timestamp
        assert Snapshot.read(path) == original

    @pytest.mark.parametrize(("attempt", "passed"), [(2, 10), (1, 9)])
    def test_a_later_attempt_of_the_same_run_replaces_the_result(
        self, tmp_path, attempt, passed
    ) -> None:
        def result(attempt: int, passed: int) -> Snapshot:
            snap = make_snapshot(record="tests")
            snap.manifest.source.workflow_run = 7
            snap.manifest.source.run_attempt = attempt
            snap.manifest.source.timestamp = f"2026-01-0{attempt}T00:00:00Z"
            snap.payload = {"passed": passed, "failed": 10 - passed}
            return snap

        SnapshotStore(tmp_path).ingest("molpy", result(1, 9), if_exists="skip")
        path = SnapshotStore(tmp_path).ingest("molpy", result(attempt, 10), if_exists="skip")

        assert Snapshot.read(path).payload["passed"] == passed
        (entry,) = SnapshotIndex(tmp_path).entries("molpy", "tests")
        assert entry["timestamp"] == f"2026-01-0{attempt}T00:00:00Z"
        # A late upload of the first attempt does not bring the failure back.
        SnapshotStore(tmp_path).ingest("molpy", result(1, 0), if_exists="skip")
        assert Snapshot.read(path).payload["passed"] == passed

    @pytest.mark.parametrize("field", ["project", "record", "profile", "commit"])
    @pytest.mark.parametrize("unsafe", ["../escape", "/escape", r"..\escape", "C:escape"])
    def test_rejects_unsafe_snapshot_components(self, tmp_path, field, unsafe) -> None:
        snap = make_snapshot()
        project = "molpy"
        if field == "project":
            project = unsafe
        elif field == "commit":
            snap.manifest.record = "tests"
            snap.manifest.source.commit = unsafe
        else:
            setattr(snap.manifest, field, unsafe)
        with pytest.raises(ValueError, match="path component"):
            SnapshotStore(tmp_path).ingest(project, snap)
        assert list(tmp_path.iterdir()) == []

    def test_rejects_snapshot_symlink_escape(self, tmp_path) -> None:
        root = tmp_path / "data"
        root.mkdir()
        outside = tmp_path / "outside"
        outside.mkdir()
        (root / "snapshots").symlink_to(outside, target_is_directory=True)
        with pytest.raises(ValueError, match="data root"):
            SnapshotStore(root).ingest("molpy", make_snapshot())
        assert list(outside.iterdir()) == []


class TestSnapshotIndex:
    @pytest.mark.parametrize("field", ["project", "record"])
    @pytest.mark.parametrize("unsafe", ["", ".", "..", "../escape", "/escape", r"..\escape"])
    def test_rejects_unsafe_index_components(self, tmp_path, field, unsafe) -> None:
        project, record = (unsafe, "benchmark") if field == "project" else ("molpy", unsafe)
        with pytest.raises(ValueError, match="path component"):
            SnapshotIndex(tmp_path).path(project, record)

    def test_rejects_index_symlink_escape(self, tmp_path) -> None:
        root = tmp_path / "data"
        root.mkdir()
        outside = tmp_path / "outside"
        outside.mkdir()
        (root / "index").symlink_to(outside, target_is_directory=True)
        with pytest.raises(ValueError, match="data root"):
            SnapshotIndex(root).put("molpy", make_snapshot(), relative_path="snapshot.json")
        assert list(outside.iterdir()) == []

    def test_reports_membership_per_record(self, tmp_path) -> None:
        snap = make_snapshot()
        SnapshotStore(tmp_path).ingest("molpy", snap)
        index = SnapshotIndex(tmp_path)

        assert index.get("molpy", "benchmark", snap.snapshot_id())
        assert not index.get("molpy", "coverage", snap.snapshot_id())
        assert not index.get("molrs", "benchmark", snap.snapshot_id())


class TestGenerations:
    def test_a_new_generation_of_the_same_commit_is_indexed(self, tmp_path) -> None:
        """Generation 2 is a separate history, even at the same commit."""
        first = make_snapshot()
        second = first.model_copy(
            update={
                "manifest": first.manifest.model_copy(
                    update={"tracking": Tracking(enabled=True, generation=2)}
                )
            }
        )
        SnapshotStore(tmp_path).ingest("molpy", first, if_exists="skip")
        SnapshotStore(tmp_path).ingest("molpy", second, if_exists="skip")

        entries = list(SnapshotIndex(tmp_path).entries("molpy", "benchmark"))
        assert [(e["generation"], e["snapshot_id"]) for e in entries] == [
            (1, "benchmark-12-linux-x86_64-g1-campaign-one"),
            (2, "benchmark-12-linux-x86_64-g2-campaign-one"),
        ]

    def test_same_commit_campaigns_have_independent_observations(self, tmp_path) -> None:
        first = make_snapshot()
        second = make_snapshot(observation="campaign-two")
        a = SnapshotStore(tmp_path).ingest("molpy", first)
        b = SnapshotStore(tmp_path).ingest("molpy", second)
        assert a != b
        entries = list(SnapshotIndex(tmp_path).entries("molpy", "benchmark"))
        assert [e["observation_id"] for e in entries] == ["campaign-one", "campaign-two"]
        assert entries[0]["commit"] == entries[1]["commit"]

    @pytest.mark.parametrize("change", ["payload", "source", "provenance"])
    def test_reused_observation_rejects_conflicts_even_when_skipping(
        self, tmp_path, change
    ) -> None:
        original = make_snapshot()
        path = SnapshotStore(tmp_path).ingest("molpy", original)
        different = make_snapshot()
        if change == "payload":
            different.payload["metrics"]["mean_ns"] = 13
        elif change == "source":
            different.manifest.source.commit = "another-commit"
        else:
            different.manifest.provenance = {"bundle_sha256": "different"}
        with pytest.raises(ValueError, match="conflicting benchmark observation"):
            SnapshotStore(tmp_path).ingest("molpy", different, if_exists="skip")
        assert Snapshot.read(path) == original
        assert len(list(SnapshotIndex(tmp_path).entries("molpy", "benchmark"))) == 1

    def test_identical_retry_recovers_a_snapshot_not_yet_indexed(self, tmp_path) -> None:
        snap = make_snapshot()
        SnapshotStore(tmp_path).write("molpy", snap)
        SnapshotStore(tmp_path).ingest("molpy", snap, if_exists="skip")
        assert len(list(SnapshotIndex(tmp_path).entries("molpy", "benchmark"))) == 1

    def test_profiles_with_delimiters_cannot_alias_observations(self) -> None:
        first = make_snapshot(observation="x-g1-y")
        second = make_snapshot(observation="y")
        first.manifest.profile = "a"
        second.manifest.profile = "a-g1-x"
        assert first.snapshot_id() != second.snapshot_id()


class TestListing:
    def test_library_ingest_keeps_the_listing_current(self, tmp_path) -> None:
        """The site only sees projects index-listing.json names."""
        import json

        SnapshotStore(tmp_path).ingest("molpy", make_snapshot())
        listing = json.loads((tmp_path / "index-listing.json").read_text())
        assert listing["indexes"] == ["index/molpy/benchmark.jsonl"]
