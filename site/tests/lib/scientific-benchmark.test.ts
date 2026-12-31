import assert from "node:assert/strict";
import { describe, expect, it } from "@rstest/core";
import { readPayload } from "@/lib/payload";
import { headlineOf as headline, verdictOf as verdict } from "@/lib/record-summary";
import { readScientificBenchmark } from "@/lib/scientific-benchmark";
import { scientificBenchmark } from "../fixtures/scientific-benchmark";

const headlineOf = (raw: unknown, producer?: string) => headline(readPayload(raw, producer));
const verdictOf = (raw: unknown, producer?: string) => verdict(readPayload(raw, producer));
describe("scientific benchmark payload", () => {
  it("reads the complete matrix and actual environment without flattening it", () => {
    const b = scientificBenchmark();
    expect(readScientificBenchmark(b)).toEqual(b);
    expect(verdictOf(b)).toEqual({
      status: "Passed",
    });
    expect(headlineOf(b)).toBe("4/4 numerical passed · 0 failed · 0 incomplete");
    expect(readPayload(b).measure).toBeNull();
  });

  it("keeps failed and incomplete observations visible", () => {
    const b = scientificBenchmark();
    const result = b.results[0];
    assert(result);
    result.numerical = "fail";
    Object.assign(b.summary, { passed: 3, failed: 1, complete: false });
    expect(verdictOf(b)).toEqual({ status: "Failed" });
    result.numerical = "unverified";
    result.status = "timeout";
    Object.assign(b.summary, { failed: 0, incomplete: 1 });
    expect(verdictOf(b)).toEqual({ status: "Incomplete" });
  });

  it("reports historical regressions independently of numerical completeness", () => {
    const b = scientificBenchmark();
    b.summary.performance_regressions = 1;
    b.summary.historical_status = "fail";
    expect(verdictOf(b)).toEqual({ status: "Failed" });
  });

  it("does not promote an empty required set", () => {
    const b = scientificBenchmark();
    b.results.forEach((r) => {
      r.required = false;
    });
    Object.assign(b.summary, { required: 0, passed: 0 });
    expect(verdictOf(b).status).toBe("Incomplete");
  });

  it("does not mistake a malformed producer payload with no schema for passing tests", () => {
    const payload = { passed: 999, failed: 0 };
    expect(verdictOf(payload, "atomiverse-benchmarks").status).toBe("Invalid benchmark");
    expect(headlineOf(payload, "atomiverse-benchmarks")).toBe(
      "Invalid or unsupported scientific benchmark",
    );
    expect(readPayload(payload, "atomiverse-benchmarks").measure).toBeNull();
  });

  const valid = scientificBenchmark();
  const first = valid.results[0],
    row = valid.matrix.rows[0];
  assert(first && row);
  const { schema, protocol, ...rest } = valid;
  const { "pyscf.cpu": missingColumn, ...values } = row.values;
  assert(missingColumn);
  const results = (change: object) => [{ ...first, ...change }, ...valid.results.slice(1)];
  const matrix = (values: object) => ({ ...valid.matrix, rows: [{ ...row, values }] });
  it.each([
    { ...valid, schema: "atomiverse.scientific-benchmark/2" },
    { ...rest, protocol },
    { ...rest, schema },
    ...[{ failed: -1 }, { passed: NaN }, { incomplete: "0" }, { complete: false }].map(
      (change) => ({ ...valid, summary: { ...valid.summary, ...change } }),
    ),
    { ...valid, results: results({ numerical: "fail" }) },
    { ...valid, results: results({ status: "timeout" }) },
    { ...valid, results: [...valid.results, first] },
    { ...valid, matrix: matrix(values) },
    { ...valid, matrix: matrix({ ...row.values, "atv.cpu.direct": [null] }) },
    { ...valid, matrix: { ...valid.matrix, rows: [row, row] } },
    { ...valid, matrix: { ...valid.matrix, columns: [...valid.matrix.columns, "pyscf.cpu"] } },
    { ...valid, environment: {} },
  ])("rejects malformed/contradictory scientific records before generic readers", (invalid) => {
    const b = { ...invalid, passed: 999, failed: 0 };
    expect(readScientificBenchmark(b)).toBeNull();
    expect(verdictOf(b)).toEqual({ status: "Invalid benchmark" });
    expect(headlineOf(b)).toBe("Invalid or unsupported scientific benchmark");
    expect(readPayload(b).measure).toBeNull();
  });
});
