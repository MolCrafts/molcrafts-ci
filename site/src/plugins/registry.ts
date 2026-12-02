import type { ProjectContext, RecordTabPlugin } from "./types";

const registry: RecordTabPlugin[] = [];

/** Register a record-tab plugin. Safe to call at module load from any entry. */
export function registerPlugin(plugin: RecordTabPlugin): void {
  if (registry.some((p) => p.id === plugin.id || (plugin.record && p.record === plugin.record)))
    throw new Error(`Duplicate record tab: ${plugin.id}`);
  registry.push(plugin);
}

export function pluginsFor(ctx: ProjectContext): RecordTabPlugin[] {
  return registry
    .filter((p) => !p.record || ctx.records.includes(p.record))
    .sort((a, b) => a.order - b.order || a.id.localeCompare(b.id));
}

export function pluginForRecord(record: string) {
  return registry.find((p) => p.record === record);
}
