import { describe, expect, it } from "@rstest/core";
import { readPayload } from "@/lib/payload";
import {
  currentSeries,
  type DomainState,
  deltaOf,
  type HistoryPoint,
  headlineOf as headline,
  presentationOf,
  summarise,
  unreadable,
  verdictOf as verdict,
} from "@/lib/record-summary";
import type { IndexEntry, Snapshot } from "@/lib/snapshot-data";

import { entry } from "../fixtures/index-entry";

const body = (payload: unknown): Snapshot => ({ payload: readPayload(payload) });

const headlineOf = (raw: unknown, producer?: string) => headline(readPayload(raw, producer));
const verdictOf = (raw: unknown, producer?: string) => verdict(readPayload(raw, producer));
describe("verdictOf", () => {
  it("reports failure only when the payload counts one", () => {
    expect(verdictOf({ passed: 184, failed: 3, skipped: 0 })).toEqual({
      status: "Failed",
    });
    expect(verdictOf({ passed: 418, failed: 0, skipped: 0 }).status).toBe("Passed");
  });

  it("says 'no verdict' rather than inventing one", () => {
    // Coverage targets and benchmark thresholds are not in the schema, so a
    // coverage payload must not be scored as pass or fail.
    expect(verdictOf({ totals: { lines: 82.3 } })).toEqual({
      status: "No verdict",
    });
    expect(verdictOf(undefined).status).toBe("No verdict");
  });
});

describe("headlineOf", () => {
  it("summarises each real payload shape", () => {
    expect(headlineOf({ passed: 418, failed: 0, skipped: 0 })).toBe("418 passed · 0 failed");
    expect(headlineOf({ totals: { lines: 82.3 } })).toBe("82.3% lines");
    expect(headlineOf({ totals: { lines: 88 } })).toBe("88.0% lines");
    expect(headlineOf({ metrics: { mean_ns: 12.5 } })).toBe("12.5 ns mean");
    expect(headlineOf({ max_abs_error: 1.2e-8 })).toBe("1.2e-8 max abs error");
  });

  it("falls back to the first scalar for a shape it has never seen", () => {
    expect(headlineOf({ suite: "neighbor_list" })).toBe("Suite neighbor_list");
  });

  it("returns a dash rather than throwing on junk", () => {
    expect(headlineOf(null)).toBe("—");
    expect(headlineOf({})).toBe("—");
  });
});

describe("history", () => {
  const point = (payload: unknown, producer = "pytest"): HistoryPoint => ({
    entry: entry({ producer }),
    measure: readPayload(payload).measure,
    failed: false,
  });
  const tests = (passed: number, producer?: string) =>
    point({ passed, failed: 0, skipped: 0 }, producer);
  const unread: HistoryPoint = { entry: entry(), measure: null, error: "503", failed: false };

  it("compares the two newest generations", () => {
    expect(deltaOf([tests(9), tests(10)])).toEqual({ text: "+1", better: true });
    expect(deltaOf([tests(10)])).toBeNull();
  });
  it("states no change across a gap, another producer or another measure", () => {
    expect(deltaOf([tests(9), unread, tests(10)])).toBeNull();
    expect(deltaOf([tests(9), tests(4198, "cargo-test")])).toBeNull();
    expect(deltaOf([point({ totals: { lines: 80 } }), tests(10)])).toBeNull();
  });
  it("does not judge a number it does not know", () => {
    expect(deltaOf([point({ failed: 1 }), point({ failed: 3 })])).toEqual({
      text: "+2",
      better: null,
    });
  });
  it("draws one line through one kind of measurement", () => {
    const rust = [tests(4198, "cargo-test"), unread, tests(4263, "cargo-test")];
    const series = currentSeries([tests(1071), ...rust]);
    expect(series.map((p) => p.measure.value)).toEqual([4198, 4263]);
    expect(currentSeries([unread])).toEqual([]);
  });
});

describe("record summaries", () => {
  const mac = entry({ snapshot_id: "mac", profile: "macos-aarch64" });
  const linux = entry({ snapshot_id: "linux" });
  const older = entry({ snapshot_id: "older" });
  const rows = [mac, linux, older];
  const read = async (row: IndexEntry): Promise<Snapshot> => {
    if (row === older) return { error: "missing body" };
    return body({ passed: 20, failed: row === mac ? 4 : 0, skipped: 0 });
  };
  it("uses the newest profile when no available profile was selected", async () => {
    for (const choice of [null, "unknown"]) {
      const summary = await summarise("tests", rows, choice, read);
      expect(summary.entry).toBe(mac);
      expect(summary.history.map((p) => p.failed)).toEqual([true]);
      expect(summary.headline).toBe("20 passed · 4 failed");
    }
  });
  it("uses one machine for the headline, status and oldest-first history", async () => {
    const s = await summarise("tests", rows, linux.profile, read);
    expect(s.entry).toBe(linux);
    expect(s.profiles).toEqual(["linux-x86_64", "macos-aarch64"]);
    expect(s.status).toBe("Passed");
    expect(s.history.map((p) => p.entry)).toEqual([older, linux]);
    expect(s.history[0]).toMatchObject({ measure: null, error: "missing body" });
    expect(s.history[1]?.measure?.value).toBe(20);
  });
  it("limits requests after selecting the profile", async () => {
    const rows = Array.from({ length: 30 }, (_, i) =>
      entry({ snapshot_id: String(i), profile: i % 2 ? linux.profile : mac.profile }),
    );
    const requests: IndexEntry[] = [];
    const s = await summarise("tests", rows, linux.profile, async (row) => {
      requests.push(row);
      return body({ value: 1 });
    });
    expect(requests).toHaveLength(12);
    expect(requests.every((row) => row.profile === linux.profile)).toBe(true);
    expect(s.history).toHaveLength(12);
  });
  it("distinguishes an empty index, index failure and body failure, preserving the reason", async () => {
    expect((await summarise("tests", [], null, read)).status).toBe("No snapshot");
    expect(unreadable("tests", "bad index")).toMatchObject({
      status: "Index unavailable",
      problem: { sentence: "Could not load the tests index.", detail: "bad index" },
    });
    expect(await summarise("tests", [older], null, read)).toMatchObject({
      status: "Body unavailable",
      problem: { sentence: "Could not load the tests record.", detail: "missing body" },
    });
  });
  it("maps the CI vocabulary to family presentations (C7.2)", () => {
    for (const [state, presentation] of Object.entries({
      Passed: "Completed",
      Failed: "Failed",
      "No verdict": "No verdict",
      "Body unavailable": "Unavailable",
      "Index unavailable": "Unavailable",
      "Invalid benchmark": "Unavailable",
      Incomplete: "Warning",
      "No snapshot": "Draft",
      Unverified: "Warning",
    } satisfies Record<DomainState, ReturnType<typeof presentationOf>>))
      expect(presentationOf(state as DomainState)).toBe(presentation);
  });
});
