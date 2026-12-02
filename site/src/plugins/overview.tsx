import { Spinner } from "@fluentui/react-components";
import { RecordIssue } from "@/components/record-issue";
import { RecordTable } from "@/components/record-table";
import { RecordTrends } from "@/components/record-trends";
import { PublicationSummary } from "@/components/status-badge";
import { EmptyState } from "@/components/view-state";
import { useProjectRecords } from "@/lib/project-records";
import type { RecordSummary } from "@/lib/record-summary";
import { relativeTime } from "@/lib/snapshot-data";
import type { RecordTabPlugin } from "@/plugins/types";
import { useRecordStyles } from "@/styles/records";

function ProjectFacts({ records }: { records: RecordSummary[] }) {
  const styles = useRecordStyles();
  const latest = records
    .map((r) => r.entry?.timestamp ?? "")
    .sort()
    .at(-1);
  const { profiles } = useProjectRecords();
  return (
    <div className={styles.factRow}>
      <dl className={styles.facts}>
        <div>
          <dt>Records</dt>
          <dd className={styles.value}>{records.length}</dd>
        </div>
        <div>
          <dt>Snapshots</dt>
          <dd className={styles.value}>{records.reduce((n, r) => n + r.entries.length, 0)}</dd>
        </div>
        <div>
          <dt>Last published</dt>
          <dd className={styles.value}>{relativeTime(latest)}</dd>
        </div>
        {profiles.length > 0 && (
          <div>
            <dt>{profiles.length === 1 ? "Profile" : "Profiles"}</dt>
            <dd className={styles.value}>
              {profiles.length === 1 ? profiles[0] : profiles.length}
            </dd>
          </div>
        )}
      </dl>
      <div className={styles.summary}>
        <PublicationSummary states={records.map((record) => record.status)} />
      </div>
    </div>
  );
}

function OverviewPanel() {
  const { records } = useProjectRecords();
  const styles = useRecordStyles();
  if (!records) return <Spinner label="Loading records…" />;
  const available = records.filter((r) => !r.problem);
  const failures = records.flatMap((r) =>
    r.problem ? [<RecordIssue key={r.record} record={r} detail={r.problem} />] : [],
  );
  const trends = records.filter((r) => r.problem || r.history.some((p) => p.measure));
  if (!available.some((r) => r.entry) && !failures.length)
    return <EmptyState title="No published records" />;
  return (
    <div className={styles.section}>
      {!records.some((r) => r.status === "Index unavailable") && <ProjectFacts records={records} />}
      {failures}
      <RecordTable records={records} />
      {trends.length > 0 && (
        <section className={styles.section}>
          <h2 className={styles.heading}>History</h2>
          <RecordTrends records={trends} />
        </section>
      )}
    </div>
  );
}

export const overviewPlugin: RecordTabPlugin = {
  id: "overview",
  label: "Overview",
  order: 0,
  Component: OverviewPanel,
};
