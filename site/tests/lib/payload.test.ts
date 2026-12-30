import { describe, expect, it } from "@rstest/core";

import {
  formatMeasure,
  formatNumber,
  formatPercent,
  readCoverage,
  readPayload,
  readScalars,
  readTests,
} from "@/lib/payload";

/* Representative published measurements. */
const TESTS = { passed: 418, failed: 0, skipped: 0 };
const COVERAGE = {
  totals: { branches: 68.9, functions: 88.0, lines: 82.3, statements: 81.5 },
  files: [
    { lines: 90.1, path: "molpy/core/frame.py", uncovered: [55, 56] },
    { lines: 74.0, path: "molpy/io/xyz.py", uncovered: [12, 13, 40] },
  ],
};
const BENCH_PYTEST = { metrics: { mean_ns: 12.5 } }; // molpy, pytest-benchmark
const BENCH_CRITERION = { suite: "neighbor_list" }; // molrs, criterion
const REGRESSION = { max_abs_error: 1.2e-8 };
const MOLREC = { schema_version: "0.1.0" };

describe("readTests", () => {
  it("reads a pass/fail count", () => {
    expect(readTests(TESTS)).toEqual({ passed: 418, failed: 0, skipped: 0 });
  });

  it("does not call a run passed when it publishes no failed count", () => {
    expect(readTests({ cases: 46, passed: 45 })).toBeNull();
  });
  it("requires the published failed count", () => {
    expect(readTests({ failures: 2 })).toBeNull();
    expect(readTests({ errors: 5 })).toBeNull();
  });

  it("returns null when there is no verdict to read", () => {
    expect(readTests(COVERAGE)).toBeNull();
    expect(readTests(null)).toBeNull();
    expect(readTests([1, 2, 3])).toBeNull();
  });
});

describe("readCoverage", () => {
  it("reads totals and files", () => {
    const c = readCoverage(COVERAGE);
    expect(c?.totals.lines).toBe(82.3);
    expect(c?.files).toHaveLength(2);
  });

  it("survives a payload with totals but no files", () => {
    expect(readCoverage({ totals: { lines: 50 } })?.files).toEqual([]);
  });

  it("reports an incomplete file row without silently dropping coverage", () => {
    expect(() => readCoverage({ totals: { lines: 1 }, files: [{ lines: 9 }] })).toThrow(
      "Missing path",
    );
    expect(() => readCoverage({ totals: { lines: 1 }, files: [{ path: "a.py" }] })).toThrow(
      "Invalid uncovered lines for a.py",
    );
  });
});

describe("readMeasure", () => {
  it("picks the number worth plotting, per shape not per record name", () => {
    expect(readPayload(TESTS).measure).toMatchObject({ label: "passed", value: 418 });
    expect(readPayload(COVERAGE).measure).toMatchObject({ label: "lines", value: 82.3, unit: "%" });
    expect(readPayload(BENCH_PYTEST).measure).toMatchObject({
      label: "mean",
      value: 12.5,
      unit: "ns",
    });
    // Charted at full precision, not re-parsed from the display string ("1.2e+7").
    expect(readPayload({ throughput: 12345678 }).measure).toMatchObject({ value: 12345678 });
    expect(readPayload(REGRESSION).measure).toMatchObject({
      label: "max abs error",
      value: 1.2e-8,
    });
  });

  it("knows which direction is an improvement", () => {
    // A benchmark getting slower is worse; a coverage percentage rising is better.
    expect(readPayload(BENCH_PYTEST).measure?.higherIsBetter).toBe(false);
    expect(readPayload(REGRESSION).measure?.higherIsBetter).toBe(false);
    expect(readPayload(COVERAGE).measure?.higherIsBetter).toBe(true);
    expect(readPayload({ failed: 3, passed: 4 }).measure?.higherIsBetter).toBeNull();
  });

  it("returns null when a producer publishes no number", () => {
    // A producer can also publish descriptive fields without a measurement:
    // both real, both unplottable. The tile must say so rather than draw a
    // chart out of nothing.
    expect(readPayload(BENCH_CRITERION).measure).toBeNull();
    expect(readPayload(MOLREC).measure).toBeNull();
  });
});

describe("readScalars", () => {
  it("flattens one level so nested metrics still say something", () => {
    expect(readScalars(BENCH_PYTEST)).toEqual([
      { label: "metrics.mean_ns", value: "12.5", number: 12.5 },
    ]);
  });

  it("keeps strings and booleans, marked non-numeric", () => {
    expect(readScalars(MOLREC)).toEqual([
      { label: "schema_version", value: "0.1.0", number: null },
    ]);
  });
});

describe("nested fields", () => {
  const nested = (raw: unknown) => {
    const payload = readPayload(raw);
    return payload.kind === "measurements" ? payload.nested : null;
  };
  it("keeps every list and deeper object a producer publishes", () => {
    const failures = [{ case_id: "a", detail: "why" }];
    expect(nested({ passed: 2, failed: 1, skipped: 0, failures })).toEqual([
      { label: "failures", value: failures },
    ]);
    expect(nested({ metrics: { mean_ns: 1, bins: { a: 1 } } })).toEqual([
      { label: "metrics.bins", value: { a: 1 } },
    ]);
  });
  it("leaves out what is empty", () => {
    expect(nested({ failures: [], note: null })).toEqual([]);
  });
});

describe("formatNumber", () => {
  it("uses scientific notation only where a decimal would be unreadable", () => {
    expect(formatNumber(12.5)).toBe("12.5");
    expect(formatNumber(1601)).toBe("1601");
    expect(formatNumber(1.2e-8)).toBe("1.2e-8");
    expect(formatNumber(0)).toBe("0");
  });
});

describe("formatPercent", () => {
  it("always keeps one decimal place", () => {
    expect(formatPercent(88)).toBe("88.0%");
    expect(formatPercent(82.3)).toBe("82.3%");
    expect(formatPercent(undefined)).toBe("—");
  });
});

describe("formatMeasure", () => {
  it("routes percentages through formatPercent", () => {
    expect(formatMeasure(88, "%")).toBe("88.0%");
    expect(formatMeasure(12.5, "ns")).toBe("12.5 ns");
    expect(formatMeasure(418)).toBe("418");
  });
});
