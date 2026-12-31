import { Field, Select } from "@fluentui/react-components";
import type { JSX } from "react";
import { type IndexEntry, relativeTime, shortCommit } from "@/lib/snapshot-data";
import { useRecordStyles } from "@/styles/records";

/**
 * How many generations the picker offers.
 *
 * A record tab answers one question — what does *this* snapshot say — so the
 * picker only has to reach the recent past. The recent trend belongs to
 * the overview, where it is read as a series rather than as a list of
 * identifiers.
 */
const HISTORY_LIMIT = 10;

interface HistorySelectProps {
  /** Newest first. */
  entries: IndexEntry[];
  selectedId: string;
  onSelect: (snapshotId: string) => void;
}

function optionLabel(entry: IndexEntry, profile: boolean): string {
  return [
    entry.observation_id,
    shortCommit(entry.commit),
    profile && entry.profile,
    entry.timestamp && relativeTime(entry.timestamp),
  ]
    .filter(Boolean)
    .join(" · ");
}

/**
 * Which published generation this tab is reading.
 *
 * A native select rather than a menu primitive: ten options is the case the
 * platform control is good at, and it brings keyboard handling, type-ahead and
 * the mobile picker without a new dependency. Shaped after `ProfileSelect`, so
 * the two controls in this header read as one family.
 */
export function HistorySelect({
  entries,
  selectedId,
  onSelect,
}: HistorySelectProps): JSX.Element | null {
  const styles = useRecordStyles();
  const shown = entries.slice(0, HISTORY_LIMIT);
  const selected = entries.find((entry) => entry.snapshot_id === selectedId);
  if (selected && !shown.includes(selected)) shown.push(selected);
  const severalProfiles = new Set(shown.map((entry) => entry.profile)).size > 1;
  return (
    <Field
      className={styles.field}
      orientation="horizontal"
      size="small"
      label="Published generation"
      hint={
        entries.length > HISTORY_LIMIT ? `Newest ${HISTORY_LIMIT} of ${entries.length}` : undefined
      }
    >
      <Select
        size="small"
        appearance="underline"
        value={selectedId}
        onChange={(event) => onSelect(event.target.value)}
      >
        {shown.map((entry) => (
          <option key={entry.snapshot_id} value={entry.snapshot_id}>
            {optionLabel(entry, severalProfiles)}
          </option>
        ))}
      </Select>
    </Field>
  );
}
