import { dataUrl } from "@/lib/data-source";
import type { ProjectContext } from "@/plugins/types";

interface IndexListing {
  indexes: string[];
  published: Record<string, string>;
}

/**
 * Parse published index paths into per-project record sets.
 * Paths look like: index/<project>/<record>.jsonl
 *
 * Order is whatever published last, first — the bare visit opens the first
 * entry, and alphabetical said nothing about which project just ran.
 */
export function projectsFromListing(listing: IndexListing): ProjectContext[] {
  const byId = new Map<string, Set<string>>();

  for (const raw of listing.indexes) {
    const match = /^index\/([^/]+)\/([^/]+)\.jsonl$/.exec(raw);
    const project = match?.[1],
      record = match?.[2];
    if (!project || !record) throw new Error(`Invalid published index path: ${raw}`);
    let set = byId.get(project);
    if (!set) {
      set = new Set();
      byId.set(project, set);
    }
    set.add(record);
  }

  const published = listing.published;
  return [...byId.entries()]
    .map(([id, records]) => ({
      id,
      records: [...records].sort(),
    }))
    .sort((a, b) => {
      const at = published[a.id];
      const bt = published[b.id];
      return (bt ?? "").localeCompare(at ?? "") || a.id.localeCompare(b.id);
    });
}

export async function loadIndexListing(signal?: AbortSignal): Promise<IndexListing> {
  const res = await fetch(dataUrl("index-listing.json"), { cache: "no-store", signal });
  if (!res.ok) {
    throw new Error(`Cannot read the index listing: ${res.status} ${res.statusText}`);
  }
  const data = (await res.json()) as IndexListing;
  if (
    !Array.isArray(data?.indexes) ||
    !data.indexes.every((path) => typeof path === "string") ||
    !data.published ||
    typeof data.published !== "object" ||
    Array.isArray(data.published) ||
    !Object.values(data.published).every((stamp) => typeof stamp === "string")
  ) {
    throw new Error("Invalid index listing: expected indexes and published timestamps");
  }
  return data;
}
