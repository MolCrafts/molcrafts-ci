/**
 * What one snapshot record says about itself.
 *
 * The overview has to state a project's posture in one row per record, and the
 * payload shape differs per record. These are pure functions over an already
 * fetched snapshot so the rules stay readable and testable.
 */
import type { ErrorBarOptions } from "@molcrafts/ui/react-error";
import { formatMeasure, type MeasureReading, metricLabel, type Payload } from "@/lib/payload";
import type { IndexEntry, Snapshot } from "@/lib/snapshot-data";
import { SCIENTIFIC_BENCHMARK_SCHEMA } from "./scientific-benchmark";

/** States that a published CI record can report. */
const presentation = {
  Passed: "Completed",
  Failed: "Failed",
  "No verdict": "No verdict",
  "Body unavailable": "Unavailable",
  "Index unavailable": "Unavailable",
  "Invalid benchmark": "Unavailable",
  Incomplete: "Warning",
  "No snapshot": "Draft",
  Unverified: "Warning",
} as const;
export type DomainState = keyof typeof presentation;
export function presentationOf(state: DomainState) {
  return presentation[state];
}
interface RecordVerdict {
  status: DomainState;
}

export interface HistoryPoint {
  entry: IndexEntry;
  /** null when that generation's body is unreadable or carries no scalar. */
  measure: MeasureReading | null;
  /** Why the body could not be read. */
  error?: string;
  failed: boolean;
}

export type MeasuredPoint = HistoryPoint & { measure: MeasureReading };
function hasMeasure(point: HistoryPoint): point is MeasuredPoint {
  return point.measure !== null;
}

export interface RecordSummary extends RecordVerdict {
  record: string;
  problem?: ErrorBarOptions;
  entries: IndexEntry[];
  profiles: string[];
  entry: IndexEntry | null;
  history: HistoryPoint[];
  headline: string;
}
export const STATUS_ORDER = [
  "Failed",
  "Unavailable",
  "Warning",
  "Completed",
  "No verdict",
  "Draft",
] as const;
export function verdictOf(payload: Payload): RecordVerdict {
  if (payload.kind === "scientific") {
    if (!payload.benchmark) return { status: "Invalid benchmark" };
    const s = payload.benchmark.summary;
    if (s.failed || s.performance_regressions) return { status: "Failed" };
    if (s.incomplete || !s.complete || s.required === 0) return { status: "Incomplete" };
    return { status: "Passed" };
  }
  return { status: payload.tests ? (payload.tests.failed ? "Failed" : "Passed") : "No verdict" };
}

/**
 * The headline for a record row.
 *
 * Keyed on what the payload contains rather than on the record name, so a project
 * that spells a record differently still gets a real headline.
 */
export function headlineOf(payload: Payload): string {
  if (payload.kind === "scientific") {
    const { benchmark } = payload;
    if (!benchmark) return "Invalid or unsupported scientific benchmark";
    const s = benchmark.summary;
    return `${s.passed}/${s.required} numerical passed · ${s.failed} failed · ${s.incomplete} incomplete`;
  }
  const { tests } = payload;
  if (tests) {
    // Skips are named only when there are some: a trailing "· 0 skipped" on
    // every green suite is words that never change anything.
    const parts = [`${tests.passed} passed`, `${tests.failed} failed`];
    if (tests.skipped > 0) parts.push(`${tests.skipped} skipped`);
    return parts.join(" · ");
  }
  // Every other record headlines the number it charts, so the row and its
  // sparkline can never be about two different things.
  const { measure } = payload;
  if (measure) return `${formatMeasure(measure.value, measure.unit)} ${measure.label}`;
  const first = payload.fields[0];
  return first ? `${metricLabel(first.label)} ${first.value}` : "—";
}

/**
 * Change against the previous generation, or null when there is none.
 *
 * Direction is not the same as good. Coverage rising is an improvement and a
 * benchmark's nanoseconds rising is a regression, so the reading carries
 * `higherIsBetter` and the colour follows that rather than the sign.
 *
 * Only the generation directly before counts. When its body is unreadable, or
 * holds another measure or comes from another producer, there is no change to
 * state: an older number would pass for the previous one.
 */
export function deltaOf(history: HistoryPoint[]): { text: string; better: boolean | null } | null {
  const [previous, latest] = history.slice(-2);
  const now = latest?.measure,
    before = previous?.measure;
  if (!now || !before || !sameSeries(previous, latest)) return null;
  const diff = now.value - before.value;
  if (diff === 0) return null;
  return {
    text: `${diff > 0 ? "+" : "−"}${formatMeasure(Number(Math.abs(diff).toPrecision(6)), now.unit)}`,
    better: now.higherIsBetter === null ? null : diff > 0 === now.higherIsBetter,
  };
}

function sameSeries(a: HistoryPoint, b: HistoryPoint): boolean {
  return (
    a.entry.producer === b.entry.producer &&
    a.measure?.label === b.measure?.label &&
    a.measure?.unit === b.measure?.unit
  );
}

/** The newest points that measure the same thing, oldest first: what one line may join. */
export function currentSeries(history: HistoryPoint[]): MeasuredPoint[] {
  const measured = history.filter(hasMeasure);
  const latest = measured.at(-1);
  if (!latest) return [];
  const same = measured.map((point) => sameSeries(point, latest));
  return measured.slice(same.lastIndexOf(false) + 1);
}

/**
 * One point per generation whose body was read, oldest first.
 *
 * Restricted to a single profile. A record can publish the same commit under
 * several profiles — `molrs/benchmark` ships linux-x86_64 and macos-aarch64 of
 * one commit — and laying those along a time axis would draw a trend out of
 * two machines rather than two moments.
 */
function toHistory(bodies: { entry: IndexEntry; snapshot: Snapshot }[]): HistoryPoint[] {
  return [...bodies].reverse().map(({ entry, snapshot }) => ({
    entry,
    measure: "payload" in snapshot ? snapshot.payload.measure : null,
    ...("error" in snapshot ? { error: snapshot.error } : {}),
    failed: "payload" in snapshot ? verdictOf(snapshot.payload).status === "Failed" : false,
  }));
}

export function recordBodyProblem(record: string, detail: string): ErrorBarOptions {
  return { sentence: `Could not load the ${record} record.`, detail };
}

export function invalidBenchmarkProblem(record: string): ErrorBarOptions {
  return {
    ...recordBodyProblem(record, `Expected schema: ${SCIENTIFIC_BENCHMARK_SCHEMA}`),
    explanation: "The published scientific benchmark does not match the supported campaign schema.",
  };
}

/**
 * A record whose index could not be read.
 *
 * It costs its own row, not the project: the other records still render,
 * and the dock lists this one as a problem with the reason.
 */
export function unreadable(record: string, reason: string): RecordSummary {
  return {
    record,
    entries: [],
    entry: null,
    profiles: [],
    history: [],
    problem: { sentence: `Could not load the ${record} index.`, detail: reason },
    headline: "—",
    status: "Index unavailable",
  };
}

const HISTORY_DEPTH = 12;

/**
 * One record, read at one profile.
 *
 * The profile decides everything downstream — headline, status and series all
 * come from the same machine. Reading the status from the newest entry while
 * charting a different profile would put two machines in one row.
 *
 * `preferred` is the project-wide choice; a record that does not publish it
 * falls back to its own newest entry rather than rendering empty.
 */
export async function summarise(
  record: string,
  entries: IndexEntry[],
  preferred: string | null,
  readSnapshot: (entry: IndexEntry) => Promise<Snapshot>,
): Promise<RecordSummary> {
  const profiles = [...new Set(entries.map((entry) => entry.profile))].sort();
  const profile = preferred && profiles.includes(preferred) ? preferred : entries[0]?.profile;
  const recent = entries.filter((entry) => entry.profile === profile).slice(0, HISTORY_DEPTH);
  const bodies = await Promise.all(
    recent.map(async (entry) => ({ entry, snapshot: await readSnapshot(entry) })),
  );
  const current = bodies[0];
  if (!current) {
    return {
      record,
      entries,
      entry: null,
      profiles,
      history: [],
      headline: "—",
      status: "No snapshot",
    };
  }

  const { entry, snapshot } = current;
  return {
    record,
    entries,
    entry,
    profiles,
    history: toHistory(bodies),
    headline: "payload" in snapshot ? headlineOf(snapshot.payload) : "—",
    ...("payload" in snapshot
      ? {
          ...verdictOf(snapshot.payload),
          ...(snapshot.payload.kind === "scientific" && !snapshot.payload.benchmark
            ? {
                problem: invalidBenchmarkProblem(record),
              }
            : {}),
        }
      : {
          status: "Body unavailable" as const,
          problem: recordBodyProblem(record, snapshot.error),
        }),
  };
}
