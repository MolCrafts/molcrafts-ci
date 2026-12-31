/**
 * Reading a snapshot payload by its shape.
 *
 * Producers differ per record and per project, and the record name is only a hint —
 * `molrs` publishes `benchmark` from criterion while `molpy` publishes it from
 * pytest-benchmark. So every reader here keys on what the payload *contains*.
 * A hand-written view per record name would drift the first time a project spells
 * one differently.
 */

import { asRecord } from "./json-object";
import { isScientificBenchmark, readScientificBenchmark } from "./scientific-benchmark";

function num(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

/** Scientific notation where a decimal would be unreadable, plain otherwise. */
export function formatNumber(v: number): string {
  if (v !== 0 && (Math.abs(v) < 1e-3 || Math.abs(v) >= 1e6)) return v.toExponential(1);
  return String(v);
}

/** Every percentage in this app keeps one decimal place — 88 → "88.0%". */
export function formatPercent(v: number | null | undefined): string {
  return v == null || Number.isNaN(v) ? "—" : `${v.toFixed(1)}%`;
}

/** Format a measure for tiles, tips and deltas. */
export function formatMeasure(value: number, unit?: string): string {
  if (unit === "%") return formatPercent(value);
  return unit ? `${formatNumber(value)} ${unit}` : formatNumber(value);
}

interface CoverageTotals {
  lines?: number;
  branches?: number;
  functions?: number;
  statements?: number;
}

export interface CoverageFile {
  path: string;
  lines?: number;
  uncoveredCount: number;
}

interface CoverageReading {
  totals: CoverageTotals;
  files: CoverageFile[];
}

function percentage(value: unknown): number | undefined {
  if (value === undefined || value === null) return undefined;
  if (typeof value !== "number" || !Number.isFinite(value) || value < 0 || value > 100)
    throw new Error(`Invalid coverage percentage: ${String(value)}`);
  return value;
}

/** A coverage payload: percentage totals, optionally with per-file rows. */
export function readCoverage(payload: unknown): CoverageReading | null {
  const p = asRecord(payload);
  const totals = p ? asRecord(p.totals) : null;
  if (!p || !totals) return null;

  const rows = p.files === undefined ? [] : p.files;
  if (!Array.isArray(rows)) throw new Error("Coverage files must be an array");
  const files: CoverageFile[] = rows.map((raw, index) => {
    const file = asRecord(raw);
    if (!file || typeof file.path !== "string" || !file.path)
      throw new Error(`Missing path for coverage file ${index + 1}`);
    const uncovered = file.uncovered;
    if (!Array.isArray(uncovered) || !uncovered.every((n) => Number.isSafeInteger(n) && n > 0))
      throw new Error(`Invalid uncovered lines for ${file.path}`);
    const count = file.uncovered_total === undefined ? uncovered.length : file.uncovered_total;
    if (typeof count !== "number" || !Number.isSafeInteger(count) || count < uncovered.length)
      throw new Error(`Invalid uncovered total for ${file.path}`);
    return { path: file.path, lines: percentage(file.lines), uncoveredCount: count };
  });

  return {
    totals: {
      lines: percentage(totals.lines),
      branches: percentage(totals.branches),
      functions: percentage(totals.functions),
      statements: percentage(totals.statements),
    },
    files,
  };
}

interface TestsReading {
  passed: number;
  failed: number;
  /** Counted separately: a skipped test is neither a pass nor a failure. */
  skipped: number;
}

/** A test payload: the one record whose result is a verdict the schema records. */
export function readTests(payload: unknown): TestsReading | null {
  const p = asRecord(payload);
  if (!p) return null;
  const passed = num(p.passed);
  const failed = num(p.failed);
  const skipped = num(p.skipped);
  if (
    passed === null ||
    failed === null ||
    skipped === null ||
    ![passed, failed, skipped].every((n) => Number.isSafeInteger(n) && n >= 0)
  )
    return null;
  return { passed, failed, skipped };
}

export function metricLabel(key: string) {
  const known: Record<string, string> = {
    "metrics.mean_ns": "Mean time (ns)",
    max_abs_error: "Maximum absolute error",
    schema_version: "Schema version",
  };
  const words = key.replace(/[._]+/g, " ");
  return known[key] ?? words.charAt(0).toUpperCase() + words.slice(1);
}
interface ScalarField {
  label: string;
  /** For display: one decimal for percentages, scientific notation at the extremes. */
  value: string;
  /** The number as published, when the field is a quantity; never parsed back from `value`. */
  number: number | null;
}

function scalar(label: string, v: unknown): ScalarField | null {
  if (typeof v === "number" && Number.isFinite(v)) {
    // Coverage-ish field names keep one decimal; everything else stays free-form.
    const percentish = /(?:^|[._])(?:lines|branches|functions|statements|percent|pct)$/i.test(
      label,
    );
    return {
      label,
      value: percentish ? v.toFixed(1) : formatNumber(v),
      number: v,
    };
  }
  if (typeof v === "string" || typeof v === "boolean") {
    return { label, value: String(v), number: null };
  }
  return null;
}

/**
 * Every scalar a payload carries, one level deep.
 *
 * A nested object contributes its own scalars under `parent.child` rather than
 * being dropped — `{"metrics": {"mean_ns": 12.5}}` has to say something.
 */
export function readScalars(payload: unknown): ScalarField[] {
  return readFields(payload).scalars;
}

/** What a payload holds that is not a scalar: a list, or an object two levels down. */
export interface NestedField {
  label: string;
  value: unknown;
}

function readFields(payload: unknown): { scalars: ScalarField[]; nested: NestedField[] } {
  const scalars: ScalarField[] = [];
  const nested: NestedField[] = [];
  const read = (label: string, value: unknown) => {
    const flat = scalar(label, value);
    if (flat) scalars.push(flat);
    else if (Array.isArray(value) ? value.length : asRecord(value)) nested.push({ label, value });
  };
  for (const [key, value] of Object.entries(asRecord(payload) ?? {})) {
    const child = asRecord(value);
    if (!child) read(key, value);
    else for (const [name, inner] of Object.entries(child)) read(`${key}.${name}`, inner);
  }
  return { scalars, nested };
}

export interface MeasureReading {
  /** What the number is, in the producer's own word. */
  label: string;
  value: number;
  unit?: string;
  /**
   * Which direction is an improvement.
   *
   * A property of the measure, not a threshold: a benchmark getting slower is
   * worse whatever the budget is. Thresholds are not in the schema and are not
   * invented here. null for a number this code does not know: it is charted,
   * but a change is neither an improvement nor a regression.
   */
  higherIsBetter: boolean | null;
}

/**
 * The one number a record is worth plotting over time.
 *
 * Keyed on shape like every other reader here, so a producer this code has
 * never seen still contributes a series as long as it publishes a scalar.
 */
function measureOf(
  payload: unknown,
  tests: TestsReading | null,
  coverage: CoverageReading | null,
  fields: ScalarField[],
): MeasureReading | null {
  if (tests) {
    return { label: "passed", value: tests.passed, higherIsBetter: true };
  }

  if (coverage?.totals.lines != null) {
    return { label: "lines", value: coverage.totals.lines, unit: "%", higherIsBetter: true };
  }

  const p = asRecord(payload);
  const mean = p ? num(asRecord(p.metrics)?.mean_ns) : null;
  if (mean != null) return { label: "mean", value: mean, unit: "ns", higherIsBetter: false };

  const maxAbs = p ? num(p.max_abs_error) : null;
  if (maxAbs != null) return { label: "max abs error", value: maxAbs, higherIsBetter: false };

  const first = fields.find((s) => s.number != null);
  if (!first || first.number == null) return null;
  return { label: metricLabel(first.label), value: first.number, higherIsBetter: null };
}

export function readPayload(raw: unknown, producer?: string) {
  if (isScientificBenchmark(raw, producer)) {
    return { kind: "scientific" as const, benchmark: readScientificBenchmark(raw), measure: null };
  }
  const tests = readTests(raw);
  const coverage = readCoverage(raw);
  const { scalars: fields, nested } = readFields(raw);
  return {
    kind: "measurements" as const,
    tests,
    coverage,
    fields,
    nested,
    measure: measureOf(raw, tests, coverage, fields),
  };
}
export type Payload = ReturnType<typeof readPayload>;
