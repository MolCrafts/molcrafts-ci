import { makeStyles, ProgressBar, Tooltip, tokens } from "@fluentui/react-components";
import { ErrorCircleFilled, WarningFilled } from "@fluentui/react-icons";
import { useState } from "react";
import { type CoverageFile, formatPercent } from "@/lib/payload";
import type { IndexEntry } from "@/lib/snapshot-data";
import { useRecordStyles } from "@/styles/records";
import { ResponsiveTable } from "./responsive-table";
import { RunLink } from "./run-link";
import { EmptyState } from "./view-state";

const useStyles = makeStyles({
  reading: { display: "inline-flex", alignItems: "center", gap: tokens.spacingHorizontalXS },
  figure: { display: "grid", minWidth: "7rem", gap: tokens.spacingVerticalXXS },
  cell: {
    display: "flex",
    alignItems: "center",
    justifyContent: "flex-end",
    gap: tokens.spacingHorizontalS,
  },
  warning: { color: tokens.colorStatusWarningForeground1 },
  failure: { color: tokens.colorStatusDangerForeground1 },
  bar: { width: "8rem", maxWidth: "100%" },
});
function bandOf(value: number) {
  if (value >= 85) return { color: "success", label: "85% or higher" } as const;
  if (value >= 70) return { color: "warning", label: "70% to under 85%" } as const;
  return { color: "error", label: "Below 70%" } as const;
}
function BandIcon({ value }: { value: number }) {
  const styles = useStyles();
  const { color, label } = bandOf(value);
  if (color === "success") return null;
  return (
    <Tooltip content={label} relationship="label">
      <span
        aria-label={label}
        role="img"
        className={color === "warning" ? styles.warning : styles.failure}
      >
        {color === "warning" ? <WarningFilled /> : <ErrorCircleFilled />}
      </span>
    </Tooltip>
  );
}
function CoverageBar({ value }: { value: number }) {
  const band = bandOf(value);
  return (
    <ProgressBar
      thickness="large"
      aria-label={`Coverage: ${band.label}`}
      value={value}
      max={100}
      color={band.color}
    />
  );
}
export function CoverageReading({ value }: { value: number }) {
  const s = useStyles();
  return (
    <div className={s.figure}>
      <span className={s.reading}>
        {formatPercent(value)}
        <BandIcon value={value} />
      </span>
      <CoverageBar value={value} />
    </div>
  );
}
const limit = 10;
export function CoverageFileTable({ files, entry }: { files: CoverageFile[]; entry: IndexEntry }) {
  const s = useRecordStyles(),
    styles = useStyles();
  const [onlyGaps, setOnlyGaps] = useState(true);
  const matches = files
    .filter((f) => !onlyGaps || f.uncoveredCount > 0)
    .sort((a, b) => b.uncoveredCount - a.uncoveredCount);
  return (
    <section className={s.section}>
      <h2 className={s.heading}>
        Files{" "}
        <span className={s.secondary}>
          {matches.length > limit ? `${limit} of ` : ""}
          {matches.length} {onlyGaps ? "with untested lines" : "files"}
        </span>
      </h2>
      {matches.length === 0 ? (
        <EmptyState
          title="No matches for untested lines."
          action="Clear filter"
          onAction={() => setOnlyGaps(false)}
        />
      ) : (
        <>
          {matches.length > limit && entry.workflow_run !== null && (
            <RunLink
              repository={entry.repository}
              run={entry.workflow_run}
              label="Open full coverage report"
            />
          )}
          <ResponsiveTable
            label="Coverage by file"
            layout="coverage"
            flexible="File"
            rows={matches.slice(0, limit)}
            rowKey={(f) => f.path}
            columns={[
              { heading: "File", render: (f) => <code className={s.code}>{f.path}</code> },
              {
                heading: "Covered",
                numeric: true,
                render: (f) => (f.lines == null ? "—" : formatPercent(f.lines)),
              },
              {
                heading: "Coverage band",
                hiddenTitle: true,
                render: (f) =>
                  f.lines == null ? (
                    "—"
                  ) : (
                    <div className={styles.cell}>
                      <div className={styles.bar}>
                        <CoverageBar value={f.lines} />
                      </div>
                      <BandIcon value={f.lines} />
                    </div>
                  ),
              },
              { heading: "Untested lines", numeric: true, render: (f) => f.uncoveredCount },
            ]}
          />
        </>
      )}
    </section>
  );
}
