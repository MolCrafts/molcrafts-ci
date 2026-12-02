import type { RecordSummary } from "@/lib/record-summary";

import { SCIENTIFIC_BENCHMARK_SCHEMA } from "@/lib/scientific-benchmark";
import { ErrorState } from "./view-state";

export function RecordIssue({
  record,
  detail,
}: {
  record: Pick<RecordSummary, "record" | "status">;
  detail: string;
}) {
  const invalidBenchmark = record.status === "Invalid benchmark";
  return (
    <ErrorState
      title={`Could not load the ${record.record} ${record.status === "Index unavailable" ? "index" : "record"}.`}
      explanation={invalidBenchmark ? detail : undefined}
      detail={invalidBenchmark ? `Expected schema: ${SCIENTIFIC_BENCHMARK_SCHEMA}` : detail}
    />
  );
}
