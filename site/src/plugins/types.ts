import type { ComponentType } from "react";

export interface ProjectContext {
  id: string;
  /** Snapshot records present in the published index for this project. */
  records: string[];
}

export interface RecordTabPlugin {
  id: string;
  label: string;
  order: number;
  record?: string;
  Component: ComponentType;
}
