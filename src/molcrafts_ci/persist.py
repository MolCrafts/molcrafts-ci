"""Git-friendly persistence for snapshots and the SnapshotIndex."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal

from molcrafts_ci.jsonutil import dumps_deterministic, read_json, write_json
from molcrafts_ci.snapshot import Snapshot


def _data_path(root: Path, *parts: str, suffix: str) -> Path:
    """Keep portable path components and existing symlinks inside the data root."""
    for part in parts:
        if part in ("", ".", "..") or any(char in part for char in "/\\:\0"):
            raise ValueError(f"unsafe path component: {part!r}")
    path = root.joinpath(*parts)
    path = path.with_name(path.name + suffix)
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"path escapes the data root: {path}")
    return path


def snapshot_path(
    root: Path,
    *,
    project: str,
    record: str,
    generation: int,
    snapshot_id: str,
) -> Path:
    return _data_path(
        root, "snapshots", project, record, str(generation), snapshot_id, suffix=".json"
    )


IfExists = Literal["fail", "skip"]


def write_snapshot(
    root: Path,
    project: str,
    snapshot: Snapshot,
    *,
    if_exists: IfExists = "fail",
) -> Path:
    """Persist an immutable snapshot file.

    Benchmarks key on observation, profile and generation. A transport retry
    with ``if_exists="skip"`` is accepted only for identical content; a reused
    observation with different content always fails. Other records are keyed on
    the commit: with ``if_exists="skip"`` the stored result stays, unless a
    later attempt of the same workflow run brings a new one.
    """
    if not snapshot.manifest.tracking.enabled:
        raise ValueError(
            "refusing to persist: tracking.enabled is false "
            "(use workflow artifacts for transient snapshots)"
        )
    path = snapshot_path(
        root,
        project=project,
        record=snapshot.manifest.record,
        generation=snapshot.manifest.tracking.generation,
        snapshot_id=snapshot.snapshot_id(),
    )
    if snapshot.manifest.record == "benchmark":
        content = dumps_deterministic(snapshot.model_dump(mode="json"))
        path.parent.mkdir(parents=True, exist_ok=True)
        # Publish a complete file atomically without replacing an observation
        # another ingest may have created after the initial path check.
        with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            try:
                os.link(fh.name, path)
            except FileExistsError:
                stored = dumps_deterministic(read_snapshot(path).model_dump(mode="json"))
                if stored != content:
                    raise ValueError(f"conflicting benchmark observation: {path}") from None
                if if_exists != "skip":
                    raise FileExistsError(f"snapshot already exists: {path}") from None
        return path
    if path.exists():
        if if_exists != "skip":
            raise FileExistsError(f"snapshot already exists: {path}")
        if not _is_rerun(snapshot, read_snapshot(path)):
            return path
    write_json(path, snapshot.model_dump(mode="json"))
    return path


def _is_rerun(snapshot: Snapshot, stored: Snapshot) -> bool:
    """Whether SNAPSHOT is from a later attempt of the workflow run that made STORED."""
    new, old = snapshot.manifest.source, stored.manifest.source
    same_run = new.workflow_run is not None and new.workflow_run == old.workflow_run
    return same_run and (new.run_attempt or 1) > (old.run_attempt or 1)


def read_snapshot(path: Path) -> Snapshot:
    return Snapshot.model_validate(read_json(path))


class SnapshotIndex:
    """Append-friendly JSONL index of tracked snapshots."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def index_path(self, project: str, record: str) -> Path:
        return _data_path(self.root, "index", project, record, suffix=".jsonl")

    def append(self, project: str, snapshot: Snapshot, *, relative_path: str) -> Path:
        if not snapshot.manifest.tracking.enabled:
            raise ValueError("refusing to index: tracking.enabled is false")
        path = self.index_path(project, snapshot.manifest.record)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(dumps_deterministic(self._entry(snapshot, relative_path), indent=None))
        return path

    def put(self, project: str, snapshot: Snapshot, *, relative_path: str) -> Path:
        """Index SNAPSHOT once: append it, or update the entry a re-run made stale."""
        record, snapshot_id = snapshot.manifest.record, snapshot.snapshot_id()
        stored = self.get(project, record, snapshot_id)
        if stored is None:
            return self.append(project, snapshot, relative_path=relative_path)
        path, entry = self.index_path(project, record), self._entry(snapshot, relative_path)
        if stored != entry:
            entries = [
                entry if e.get("snapshot_id") == snapshot_id else e
                for e in self.entries(project, record)
            ]
            path.write_text(
                "".join(dumps_deterministic(e, indent=None) for e in entries), encoding="utf-8"
            )
        return path

    @staticmethod
    def _entry(snapshot: Snapshot, relative_path: str) -> dict[str, Any]:
        entry: dict[str, Any] = {
            "snapshot_id": snapshot.snapshot_id(),
            "path": relative_path,
            "record": snapshot.manifest.record,
            "generation": snapshot.manifest.tracking.generation,
            "profile": snapshot.manifest.profile,
            "repository": snapshot.manifest.source.repository,
            "commit": snapshot.manifest.source.commit,
            "ref": snapshot.manifest.source.ref,
            "workflow_run": snapshot.manifest.source.workflow_run,
            "producer": snapshot.manifest.producer,
            "timestamp": snapshot.manifest.source.timestamp,
        }
        if snapshot.manifest.record == "benchmark":
            entry["observation_id"] = snapshot.manifest.observation_id
        return entry

    def get(self, project: str, record: str, snapshot_id: str) -> dict[str, Any] | None:
        """The index entry of this snapshot, or None."""
        found = (e for e in self.entries(project, record) if e.get("snapshot_id") == snapshot_id)
        return next(found, None)

    def has(self, project: str, record: str, snapshot_id: str) -> bool:
        """Whether this snapshot is already indexed."""
        return self.get(project, record, snapshot_id) is not None

    def entries(self, project: str, record: str) -> Iterator[dict[str, Any]]:
        path = self.index_path(project, record)
        if not path.exists():
            return
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                yield json.loads(line)


def write_index_listing(data_root: Path) -> Path:
    """Publish the set of index files, so a reader needs no directory listing.

    The site fetches the index over plain HTTP, where there is nothing to
    enumerate: it has to be told what exists. ``published`` is each project's
    newest index timestamp, so the site can open on whatever ran last without
    fetching every ``*.jsonl``. Rewritten from the tree on every ingest, so it
    stays right when a record is removed or an earlier run half-finished.
    """
    index = SnapshotIndex(data_root)
    listing: list[str] = []
    published: dict[str, str] = {}
    for path in sorted((data_root / "index").glob("*/*.jsonl")):
        project, record = path.parent.name, path.stem
        listing.append(path.relative_to(data_root).as_posix())
        stamps = [e.get("timestamp") for e in index.entries(project, record)]
        stamps = [s for s in stamps if isinstance(s, str)]
        if stamps and max(stamps) > published.get(project, ""):
            published[project] = max(stamps)
    path = data_root / "index-listing.json"
    write_json(path, {"indexes": listing, "published": published})
    return path


def ingest_snapshot(
    data_root: Path,
    project: str,
    snapshot: Snapshot,
    *,
    if_exists: IfExists = "fail",
) -> Path:
    """Write the immutable snapshot, index it and refresh ``index-listing.json``.

    Tracking must be on. Idempotent under ``if_exists="skip"``: a snapshot has
    one index entry, which describes the stored file, so re-running the call
    converges instead of growing a duplicate history.
    """
    snap_path = write_snapshot(data_root, project, snapshot, if_exists=if_exists)
    rel = snap_path.relative_to(data_root).as_posix()
    SnapshotIndex(data_root).put(project, read_snapshot(snap_path), relative_path=rel)
    write_index_listing(data_root)
    return snap_path
