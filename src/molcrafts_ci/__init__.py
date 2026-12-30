"""molcrafts-ci - shared CI engineering infrastructure for MolCrafts."""

from importlib.metadata import PackageNotFoundError, version

from molcrafts_ci.manifest import Manifest, Source, Tracking
from molcrafts_ci.snapshot import Snapshot
from molcrafts_ci.store import SnapshotIndex, SnapshotStore

__all__ = [
    "Manifest",
    "Source",
    "Tracking",
    "Snapshot",
    "SnapshotIndex",
    "SnapshotStore",
]

try:
    # pyproject is the single source; nothing here restates it.
    __version__ = version("molcrafts-ci")
except PackageNotFoundError:  # running from a source tree, uninstalled
    __version__ = "0+unknown"
