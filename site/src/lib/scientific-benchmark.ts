import { asRecord } from "./json-object";

export const SCIENTIFIC_BENCHMARK_SCHEMA = "atomiverse.scientific-benchmark/1";

export const invalidBenchmarkDetail =
  "The published scientific benchmark does not match the supported campaign schema.";

export interface ScientificBenchmark {
  schema: typeof SCIENTIFIC_BENCHMARK_SCHEMA;
  campaign_id: string;
  summary: {
    required: number;
    passed: number;
    failed: number;
    incomplete: number;
    optional_unavailable: number;
    complete: boolean;
    performance_regressions: number;
    historical_status: string;
  };
  matrix: {
    columns: string[];
    rows: {
      id: string;
      label: string;
      systems: string[];
      values: Record<string, string[]>;
      notes: string;
    }[];
  };
  environment: Record<string, unknown>;
  source: Record<string, unknown>;
  protocol: Record<string, unknown>;
  threads: number;
  repeats: number;
  warmup: number;
  started: string;
  roadmap: Record<string, unknown>[];
  results: (Record<string, unknown> & {
    row_id: string;
    system_id: string;
    participant_id: string;
    status: string;
    numerical: "pass" | "fail" | "unverified";
    required: boolean;
  })[];
}

/** Recognise the domain before generic readers, including unsupported versions. */
export function isScientificBenchmark(payload: unknown, producer?: string): boolean {
  const p = asRecord(payload),
    schema = p?.schema;
  return (
    producer === "atomiverse-benchmarks" ||
    (typeof schema === "string" && schema.startsWith("atomiverse.scientific-benchmark")) ||
    !!(p && "campaign_id" in p && "matrix" in p && "summary" in p)
  );
}

function count(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

function text(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function texts(value: unknown): value is string[] {
  return Array.isArray(value) && value.every(text);
}

/**
 * Validate the published display contract, not scientific tolerances or ratios.
 * Invalid/unsupported bundles must never fall through to generic test counts.
 */
export function readScientificBenchmark(payload: unknown): ScientificBenchmark | null {
  const p = asRecord(payload);
  if (!p || p.schema !== SCIENTIFIC_BENCHMARK_SCHEMA || !text(p.campaign_id)) return null;
  const s = asRecord(p.summary),
    m = asRecord(p.matrix),
    e = asRecord(p.environment);
  if (!s || !m || !e || !asRecord(p.source) || !asRecord(p.protocol)) return null;
  for (const key of [
    "required",
    "passed",
    "failed",
    "incomplete",
    "optional_unavailable",
    "performance_regressions",
  ]) {
    if (!count(s[key])) return null;
  }
  const required = s.required as number,
    passed = s.passed as number;
  const failed = s.failed as number,
    incomplete = s.incomplete as number;
  if (
    passed + failed + incomplete !== required ||
    typeof s.complete !== "boolean" ||
    s.complete !== (failed === 0 && incomplete === 0) ||
    !text(s.historical_status)
  )
    return null;
  if (
    !texts(m.columns) ||
    m.columns.length === 0 ||
    new Set(m.columns).size !== m.columns.length ||
    !Array.isArray(m.rows) ||
    m.rows.length === 0
  )
    return null;
  const ids = new Set<string>();
  for (const raw of m.rows) {
    const row = asRecord(raw),
      values = row && asRecord(row.values);
    if (
      !row ||
      !text(row.id) ||
      ids.has(row.id) ||
      !text(row.label) ||
      !texts(row.systems) ||
      row.systems.length === 0 ||
      !values ||
      typeof row.notes !== "string" ||
      Object.keys(values).length !== m.columns.length
    )
      return null;
    ids.add(row.id);
    for (const col of m.columns) {
      if (!Object.hasOwn(values, col) || !texts(values[col]) || values[col].length === 0)
        return null;
    }
  }
  if (
    !(e.cpu_model === null || typeof e.cpu_model === "string") ||
    !text(e.os) ||
    !text(e.python) ||
    !Array.isArray(e.gpus) ||
    !e.gpus.every((g) => typeof g === "string" || asRecord(g))
  )
    return null;
  for (const key of ["physical_cores", "logical_cpus", "host_memory_bytes"]) {
    if (e[key] !== null && !count(e[key])) return null;
  }
  if (
    !count(p.threads) ||
    p.threads === 0 ||
    !count(p.repeats) ||
    p.repeats === 0 ||
    !count(p.warmup) ||
    !text(p.started) ||
    !Array.isArray(p.roadmap) ||
    !p.roadmap.every(asRecord) ||
    !Array.isArray(p.results)
  )
    return null;
  const totals = { pass: 0, fail: 0, unverified: 0 };
  const cells = new Set<string>();
  let optionalUnavailable = 0;
  for (const raw of p.results) {
    const result = asRecord(raw);
    if (
      !result ||
      !text(result.row_id) ||
      !ids.has(result.row_id) ||
      !text(result.system_id) ||
      !text(result.participant_id) ||
      !m.columns.includes(result.participant_id) ||
      typeof result.required !== "boolean" ||
      !text(result.status) ||
      !["pass", "fail", "unverified"].includes(String(result.numerical))
    )
      return null;
    const id = JSON.stringify([result.row_id, result.system_id, result.participant_id]);
    if (cells.has(id)) return null;
    cells.add(id);
    if (result.numerical === "pass" && result.status !== "completed") return null;
    if (result.required) totals[result.numerical as keyof typeof totals]++;
    else if (result.status !== "completed") optionalUnavailable++;
  }
  if (
    totals.pass !== passed ||
    totals.fail !== failed ||
    totals.unverified !== incomplete ||
    optionalUnavailable !== s.optional_unavailable
  )
    return null;
  return p as unknown as ScientificBenchmark;
}
