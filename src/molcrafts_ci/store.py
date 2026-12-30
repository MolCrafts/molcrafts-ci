"""Git-friendly persistence: the snapshots of a data root, and the index of them."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal

from molcrafts_ci.jsonutil import dumps_deterministic, write_json
from molcrafts_ci.snapshot import Snapshot

IfExists = Literal["fail", "skip"]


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


class SnapshotIndex:
    """Append-friendly JSONL index of tracked snapshots."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def path(self, project: str, record: str) -> Path:
        return _data_path(self.root, "index", project, record, suffix=".jsonl")

    def entries(self, project: str, record: str) -> Iterator[dict[str, Any]]:
        path = self.path(project, record)
        if not path.exists():
            return
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                yield json.loads(line)

    def get(self, project: str, record: str, snapshot_id: str) -> dict[str, Any] | None:
        """The index entry of this snapshot, or None."""
        found = (e for e in self.entries(project, record) if e.get("snapshot_id") == snapshot_id)
        return next(found, None)

    def put(self, project: str, snapshot: Snapshot, *, relative_path: str) -> None:
        """Index SNAPSHOT once: append it, or update the entry a re-run made stale."""
        if not snapshot.manifest.tracking.enabled:
            raise ValueError("refusing to index: tracking.enabled is false")
        record, snapshot_id = snapshot.manifest.record, snapshot.snapshot_id()
        path, entry = self.path(project, record), self._entry(snapshot, relative_path)
        stored = self.get(project, record, snapshot_id)
        if stored is None:
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as fh:
                fh.write(dumps_deterministic(entry, indent=None))
        elif stored != entry:
            entries = [
                entry if e.get("snapshot_id") == snapshot_id else e
                for e in self.entries(project, record)
            ]
            path.write_text(
                "".join(dumps_deterministic(e, indent=None) for e in entries), encoding="utf-8"
            )

    def write_listing(self) -> None:
        """Publish the set of index files, so a reader needs no directory listing.

        The site fetches the index over plain HTTP, where there is nothing to
        enumerate: it has to be told what exists. ``published`` is each project's
        newest index timestamp, so the site can open on whatever ran last without
        fetching every ``*.jsonl``. Rewritten from the tree on every ingest, so it
        stays right when a record is removed or an earlier run half-finished.
        """
        listing: list[str] = []
        published: dict[str, str] = {}
        for path in sorted((self.root / "index").glob("*/*.jsonl")):
            project, record = path.parent.name, path.stem
            listing.append(path.relative_to(self.root).as_posix())
            stamps = [e.get("timestamp") for e in self.entries(project, record)]
            stamps = [s for s in stamps if isinstance(s, str)]
            if stamps and max(stamps) > published.get(project, ""):
                published[project] = max(stamps)
        write_json(self.root / "index-listing.json", {"indexes": listing, "published": published})

    @staticmethod
    def _entry(snapshot: Snapshot, relative_path: str) -> dict[str, Any]:
        manifest = snapshot.manifest
        entry: dict[str, Any] = {
            "snapshot_id": snapshot.snapshot_id(),
            "path": relative_path,
            "record": manifest.record,
            "generation": manifest.tracking.generation,
            "profile": manifest.profile,
            "repository": manifest.source.repository,
            "commit": manifest.source.commit,
            "ref": manifest.source.ref,
            "workflow_run": manifest.source.workflow_run,
            "producer": manifest.producer,
            "timestamp": manifest.source.timestamp,
        }
        if manifest.record == "benchmark":
            entry["observation_id"] = manifest.observation_id
        return entry


class SnapshotStore:
    """The published history: immutable snapshot files, and the index a reader starts from."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.index = SnapshotIndex(root)

    def ingest(self, project: str, snapshot: Snapshot, *, if_exists: IfExists = "fail") -> Path:
        """Write the immutable snapshot, index it and refresh ``index-listing.json``.

        Tracking must be on. Idempotent under ``if_exists="skip"``: a snapshot has
        one index entry, which describes the stored file, so re-running the call
        converges instead of growing a duplicate history.
        """
        path = self.write(project, snapshot, if_exists=if_exists)
        relative = path.relative_to(self.root).as_posix()
        self.index.put(project, Snapshot.read(path), relative_path=relative)
        self.index.write_listing()
        return path

    def write(self, project: str, snapshot: Snapshot, *, if_exists: IfExists = "fail") -> Path:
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
        path = self._path(project, snapshot)
        if snapshot.manifest.record == "benchmark":
            self._write_observation(path, snapshot, if_exists)
        elif not path.exists():
            write_json(path, snapshot.model_dump(mode="json"))
        elif if_exists != "skip":
            raise FileExistsError(f"snapshot already exists: {path}")
        elif snapshot.is_rerun_of(Snapshot.read(path)):
            write_json(path, snapshot.model_dump(mode="json"))
        return path

    def _path(self, project: str, snapshot: Snapshot) -> Path:
        record, generation = snapshot.manifest.record, snapshot.manifest.tracking.generation
        parts = ("snapshots", project, record, str(generation), snapshot.snapshot_id())
        return _data_path(self.root, *parts, suffix=".json")

    @staticmethod
    def _write_observation(path: Path, snapshot: Snapshot, if_exists: IfExists) -> None:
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
                stored = dumps_deterministic(Snapshot.read(path).model_dump(mode="json"))
                if stored != content:
                    raise ValueError(f"conflicting benchmark observation: {path}") from None
                if if_exists != "skip":
                    raise FileExistsError(f"snapshot already exists: {path}") from None
