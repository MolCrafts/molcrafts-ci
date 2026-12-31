import type { IndexEntry } from "@/lib/snapshot-data";
export const entry = (over: Partial<IndexEntry> = {}): IndexEntry => ({
  snapshot_id: "s1",
  path: "snapshots/x.json",
  record: "tests",
  generation: 1,
  profile: "linux-x86_64",
  commit: "c3d4e5f60718293a4b5c6d7e8f901234",
  timestamp: "2026-09-20T08:05:00Z",
  producer: "pytest",
  repository: "MolCrafts/molpy",
  workflow_run: null,
  ...over,
});
