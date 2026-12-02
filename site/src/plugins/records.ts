/**
 * The records this app knows how to open, as data.
 *
 * Kept out of the component file so the resolution rule — which on-disk record
 * opens which tab — can be exercised without rendering anything. Getting this
 * wrong is invisible in a type check and shows up as a click that does nothing.
 */
export interface RecordDescriptor {
  /** Tab id. `conv` is Coverage (Codecov replacement), not conformance. */
  id: string;
  label: string;
  record: string;
  order: number;
}

export const RECORDS: RecordDescriptor[] = [
  { id: "tests", label: "Tests", record: "tests", order: 10 },
  { id: "conv", label: "Coverage", record: "coverage", order: 20 },
  { id: "benchmark", label: "Benchmark", record: "benchmark", order: 30 },
  { id: "regression", label: "Regression", record: "regression", order: 40 },
  { id: "molrec", label: "MolRec", record: "molrec", order: 50 },
  { id: "conformance", label: "Conformance", record: "conformance", order: 60 },
];
