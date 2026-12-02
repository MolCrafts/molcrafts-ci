import { metricLabel, type Payload } from "@/lib/payload";
import { invalidBenchmarkDetail } from "@/lib/scientific-benchmark";
import type { IndexEntry } from "@/lib/snapshot-data";
import { useRecordStyles } from "@/styles/records";
import { CoverageFileTable, CoverageReading } from "./coverage-file-table";
import { RecordIssue } from "./record-issue";
import { ScientificBenchmarkView } from "./scientific-benchmark-view";
import { EmptyState } from "./view-state";

export function PayloadView({ payload, entry }: { payload: Payload; entry: IndexEntry }) {
  const styles = useRecordStyles();
  if (payload.kind === "scientific") {
    const { benchmark } = payload;
    return benchmark ? (
      <ScientificBenchmarkView benchmark={benchmark} />
    ) : (
      <RecordIssue
        record={{ record: entry.record, status: "Invalid benchmark" }}
        detail={invalidBenchmarkDetail}
      />
    );
  }

  const { coverage, tests, fields } = payload;
  if (
    coverage &&
    (coverage.files.length || Object.values(coverage.totals).some((value) => value !== undefined))
  ) {
    return (
      <>
        <dl className={styles.facts}>
          {(["lines", "branches", "functions", "statements"] as const).map((key) => {
            const value = coverage.totals[key];
            if (value == null) return null;
            const label = metricLabel(key);
            return (
              <div key={key}>
                <dt>{label}</dt>
                <dd className={styles.value}>
                  <CoverageReading value={value} />
                </dd>
              </div>
            );
          })}
        </dl>
        {coverage.files.length > 0 && <CoverageFileTable files={coverage.files} entry={entry} />}
      </>
    );
  }

  const counted = new Set(["passed", "failed", "skipped"]);
  const metrics = tests
    ? [
        { label: "Tests", value: tests.passed + tests.failed + tests.skipped },
        { label: "Passed", value: tests.passed },
        { label: "Failed", value: tests.failed },
        { label: "Skipped", value: tests.skipped },
        ...fields.filter((field) => !counted.has(field.label)),
      ]
    : fields;
  if (!metrics.length) return <EmptyState title="No measurements" />;
  return (
    <dl className={styles.facts}>
      {metrics.map(({ label, value }) => (
        <div key={label}>
          <dt>{metricLabel(label)}</dt>
          <dd className={styles.value}>
            {["suite", "schema_version"].includes(label) ? (
              <code className={styles.code}>{value}</code>
            ) : (
              value
            )}
          </dd>
        </div>
      ))}
    </dl>
  );
}
