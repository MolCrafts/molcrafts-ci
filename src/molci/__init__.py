"""Public short import: ``import molci as mci``.

Re-exports the ``molcrafts_ci`` package surface so downstream code can use the
short name while the distribution remains ``molcrafts-ci``.
"""

from molcrafts_ci import (
    Manifest,
    Snapshot,
    SnapshotIndex,
    SnapshotStore,
    Source,
    Tracking,
    __version__,
)
from molcrafts_ci.producers import detect_profile, github_source

__all__ = [
    "Manifest",
    "Source",
    "Tracking",
    "Snapshot",
    "SnapshotIndex",
    "SnapshotStore",
    "detect_profile",
    "github_source",
    "__version__",
]
