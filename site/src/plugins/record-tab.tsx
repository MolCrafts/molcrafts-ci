import { Spinner } from "@fluentui/react-components";
import { ErrorBar } from "@molcrafts/ui/react-error";
import { useEffect, useState } from "react";
import { CommitLink } from "@/components/commit-link";
import { HistorySelect } from "@/components/history-select";
import { PayloadView } from "@/components/payload-view";
import { RunLink } from "@/components/run-link";
import { EmptyState } from "@/components/view-state";
import { useProjectRecords } from "@/lib/project-records";
import { recordBodyProblem } from "@/lib/record-summary";
import type { IndexEntry, Snapshot } from "@/lib/snapshot-data";
import { useUrlState } from "@/lib/use-url-state";
import { useRecordStyles } from "@/styles/records";
import type { RecordDescriptor } from "./records";
import type { RecordTabPlugin } from "./types";

/** The selected generation, its provenance and the producer’s payload. */
export function makeRecordTab(opts: RecordDescriptor): RecordTabPlugin {
  function RecordTab() {
    const { records, readSnapshot } = useProjectRecords();
    const record = records?.find((row) => row.record === opts.record);
    const styles = useRecordStyles();
    const [url, setUrl] = useUrlState();
    // An address that names a generation shows that one or says it is gone;
    // other numbers under a shared link would pass for the ones it was sent for.
    const active = url.snapshot
      ? record?.entries.find((entry) => entry.snapshot_id === url.snapshot)
      : record?.entry;
    const [loaded, setLoaded] = useState<{ entry: IndexEntry; snapshot: Snapshot } | null>(null);
    useEffect(() => {
      if (!active) return;
      let current = true;
      readSnapshot(active).then((snapshot) => {
        if (current) setLoaded({ entry: active, snapshot });
      });
      return () => {
        current = false;
      };
    }, [active, readSnapshot]);
    const snapshot = loaded?.entry === active ? loaded?.snapshot : undefined;
    if (record?.status === "Index unavailable" && record.problem)
      return <ErrorBar {...record.problem} />;
    if (!records) return <Spinner label="Loading record…" />;
    if (record?.entry && !active)
      return (
        <EmptyState
          title={`Generation ${url.snapshot} is not published`}
          action="Open the latest"
          onAction={() => setUrl({ snapshot: null })}
        />
      );
    if (!active || !record)
      return <EmptyState title={`No ${opts.label.toLowerCase()} snapshots`} />;
    return (
      <div className={styles.section}>
        <div className={styles.metadata}>
          <HistorySelect
            entries={record.entries}
            selectedId={active.snapshot_id}
            onSelect={(snapshot) => setUrl({ snapshot })}
          />

          <div className={styles.metadata}>
            <CommitLink repository={active.repository} commit={active.commit} />
            <RunLink repository={active.repository} run={active.workflow_run} />
            <code className={styles.code}>{active.profile}</code>
            <code className={styles.code}>{active.producer}</code>
          </div>
        </div>
        {!snapshot ? (
          <Spinner label="Loading snapshot…" />
        ) : "error" in snapshot ? (
          <ErrorBar {...recordBodyProblem(record.record, snapshot.error)} />
        ) : (
          <PayloadView payload={snapshot.payload} entry={active} />
        )}
      </div>
    );
  }

  return {
    id: opts.id,
    label: opts.label,
    order: opts.order,
    record: opts.record,
    Component: RecordTab,
  };
}
