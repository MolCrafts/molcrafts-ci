import { CommitLink } from "@/components/commit-link";
import { RunLink } from "@/components/run-link";
import type { RecordSummary } from "@/lib/record-summary";
import { relativeTime } from "@/lib/snapshot-data";
import { RecordLink } from "./record-button";
import { ResponsiveTable } from "./responsive-table";

import { StatusBadge } from "./status-badge";
export function RecordTable({ records }: { records: RecordSummary[] }) {
  return (
    <ResponsiveTable
      label="Records"
      layout="records"
      flexible="Reading"
      rows={records}
      rowKey={(row) => row.record}
      columns={[
        { heading: "Record", render: (row) => <RecordLink record={row.record} /> },
        {
          heading: "Status",
          render: (row) => <StatusBadge state={row.status} />,
        },
        { heading: "Reading", render: (row) => row.headline },
        {
          heading: "Commit",
          render: (row) => (
            <CommitLink repository={row.entry?.repository} commit={row.entry?.commit} />
          ),
        },
        {
          heading: "Run",
          render: (row) => (
            <RunLink repository={row.entry?.repository} run={row.entry?.workflow_run} />
          ),
        },
        {
          heading: "Published",
          numeric: true,
          render: (row) => relativeTime(row.entry?.timestamp),
        },
      ]}
    />
  );
}
