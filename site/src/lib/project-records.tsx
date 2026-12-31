import { createContext, type ReactNode, useContext, useEffect, useMemo, useState } from "react";
import {
  presentationOf,
  type RecordSummary,
  STATUS_ORDER,
  summarise,
  unreadable,
} from "@/lib/record-summary";
import {
  fetchRecordEntries,
  fetchSnapshot,
  type IndexEntry,
  newestFirst,
  type Snapshot,
} from "@/lib/snapshot-data";
import type { ProjectContext } from "@/plugins/types";

interface ProjectRecordsState {
  /** null while the project's indexes are still being read. */
  records: RecordSummary[] | null;
  /** Union of every profile the project publishes under, sorted. */
  profiles: string[];
  refresh: (record?: string) => void;
  error: string | null;
  readSnapshot: (entry: IndexEntry) => Promise<Snapshot>;
}

const ProjectRecordsContext = createContext<ProjectRecordsState | null>(null);

async function loadRecords(
  indexes: Map<string, Promise<IndexEntry[]>>,
  readSnapshot: ProjectRecordsState["readSnapshot"],
  preferredProfile: string | null,
): Promise<RecordSummary[]> {
  const summaries = await Promise.all(
    Array.from(indexes, async ([record, request]) => {
      let entries: IndexEntry[];
      try {
        entries = await request;
      } catch (err: unknown) {
        return unreadable(record, err instanceof Error ? err.message : String(err));
      }
      return summarise(record, entries, preferredProfile, readSnapshot);
    }),
  );
  return summaries.sort(
    (a, b) =>
      STATUS_ORDER.indexOf(presentationOf(a.status)) -
      STATUS_ORDER.indexOf(presentationOf(b.status)),
  );
}

/**
 * One reader of a project's indexes, for the whole shell.
 *
 * The overview table, the problems tab and the publish log all describe the
 * same set of records. Fetching once here is what keeps them from disagreeing —
 * and keeps three surfaces from issuing the same requests.
 */
export function ProjectRecordsProvider({
  project,
  profile,
  children,
}: {
  project: ProjectContext | null;
  /** Project-wide profile choice; records that lack it fall back per record. */
  profile: string | null;
  children: ReactNode;
}) {
  const [revision, setRevision] = useState(0);
  const cache = useMemo(() => {
    const bodies = new Map<string, { record: string; request: Promise<Snapshot> }>();
    function readSnapshot(entry: IndexEntry) {
      const cached = bodies.get(entry.path);
      if (cached) return cached.request;
      const request = fetchSnapshot(entry);
      bodies.set(entry.path, { record: entry.record, request });
      return request;
    }
    return { project, bodies, indexes: new Map<string, Promise<IndexEntry[]>>(), readSnapshot };
  }, [project]);
  const [result, setResult] = useState<{
    cache: typeof cache;
    revision: number;
    profile: string | null;
    records: RecordSummary[];
    error: string | null;
  } | null>(null);
  useEffect(() => {
    const { project } = cache;
    if (project)
      for (const record of project.records) {
        if (!cache.indexes.has(record))
          cache.indexes.set(record, fetchRecordEntries(project.id, record).then(newestFirst));
      }
    let cancelled = false;
    loadRecords(cache.indexes, cache.readSnapshot, profile)
      .then((next) => {
        if (!cancelled) setResult({ cache, revision, profile, records: next, error: null });
      })
      .catch((err: unknown) => {
        if (!cancelled) {
          setResult({
            cache,
            revision,
            profile,
            records: [],
            error: err instanceof Error ? err.message : String(err),
          });
        }
      });
    return () => {
      cancelled = true;
    };
  }, [cache, profile, revision]);

  const projectResult = result?.cache === cache && result.revision === revision ? result : null;
  const current = projectResult?.profile === profile ? projectResult : null;
  const records = current?.records ?? null,
    error = current?.error ?? null;
  const profiles = useMemo(
    () => [...new Set(projectResult?.records.flatMap((r) => r.profiles))].sort(),
    [projectResult],
  );

  const value = useMemo(
    () => ({
      records,
      profiles,
      error,
      refresh: (record?: string) => {
        if (record) {
          cache.indexes.delete(record);
          for (const [path, body] of cache.bodies)
            if (body.record === record) cache.bodies.delete(path);
        } else {
          cache.indexes.clear();
          cache.bodies.clear();
        }
        setRevision((n) => n + 1);
      },
      readSnapshot: cache.readSnapshot,
    }),
    [records, profiles, error, cache],
  );

  return <ProjectRecordsContext.Provider value={value}>{children}</ProjectRecordsContext.Provider>;
}

export function useProjectRecords() {
  const context = useContext(ProjectRecordsContext);
  if (!context) throw new Error("Missing project records provider");
  return context;
}
