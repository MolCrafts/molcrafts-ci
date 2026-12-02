import { dataUrl } from "@/lib/data-source";
import { asRecord } from "@/lib/json-object";
import { type Payload, readPayload } from "./payload";

export interface IndexEntry {
  snapshot_id: string;
  observation_id?: string;
  path: string;
  record: string;
  generation: number;
  profile: string;
  producer: string;
  repository: string;
  commit: string;
  timestamp: string | null;
  workflow_run: number | null;
}

export type Snapshot = { payload: Payload } | { error: string };

function isIndexEntry(value: unknown, record: string): value is IndexEntry {
  const row = asRecord(value);
  return (
    !!row &&
    row.record === record &&
    ["snapshot_id", "path", "profile", "producer", "repository", "commit"].every(
      (key) => typeof row[key] === "string" && row[key] !== "",
    ) &&
    Number.isInteger(row.generation) &&
    (row.timestamp === null || typeof row.timestamp === "string") &&
    (row.workflow_run === null || Number.isInteger(row.workflow_run)) &&
    (record !== "benchmark" || typeof row.observation_id === "string")
  );
}

export async function fetchRecordEntries(projectId: string, record: string): Promise<IndexEntry[]> {
  const url = dataUrl(`index/${encodeURIComponent(projectId)}/${encodeURIComponent(record)}.jsonl`);
  const res = await fetch(url, { cache: "no-store" });
  if (!res.ok) {
    throw new Error(`Cannot read ${record} for ${projectId}: ${res.status} ${res.statusText}`);
  }
  const entries: IndexEntry[] = [];
  const text = await res.text();
  if (text === "") return [];
  for (const [index, line] of text.replace(/\n$/, "").split("\n").entries()) {
    try {
      const row: unknown = JSON.parse(line);
      if (!isIndexEntry(row, record)) throw new Error("Invalid published index entry");
      entries.push(row);
    } catch (cause) {
      const reason = cause instanceof Error ? cause.message : String(cause);
      throw new Error(
        `Cannot read ${record} for ${projectId}: malformed index at line ${index + 1}: ${reason}`,
        { cause },
      );
    }
  }
  return entries;
}

export async function fetchSnapshot(entry: IndexEntry): Promise<Snapshot> {
  try {
    const res = await fetch(dataUrl(entry.path), { cache: "no-store" });
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
    const data = asRecord(await res.json());
    if (!data || !("payload" in data) || data.payload == null)
      throw new Error("Missing snapshot payload");
    return { payload: readPayload(data.payload, entry.producer) };
  } catch (cause) {
    return {
      error: `Cannot read ${entry.path}: ${cause instanceof Error ? cause.message : String(cause)}`,
    };
  }
}
/** Index order is append order, so "current" is the newest timestamp, not the last line. */
export function newestFirst(entries: IndexEntry[]): IndexEntry[] {
  return [...entries].sort((a, b) => (b.timestamp ?? "").localeCompare(a.timestamp ?? ""));
}

export function shortCommit(commit: string | undefined): string {
  return commit ? commit.slice(0, 7) : "—";
}

/** Coarse age, for a column the user scans rather than reads. */
export function relativeTime(iso: string | null | undefined, now: Date = new Date()): string {
  if (!iso) return "—";
  const then = Date.parse(iso);
  if (Number.isNaN(then)) return iso;
  const mins = Math.round((now.getTime() - then) / 60_000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins} min ago`;
  const hours = Math.round(mins / 60);
  if (hours < 48) return `${hours} h ago`;
  return `${Math.round(hours / 24)} d ago`;
}
