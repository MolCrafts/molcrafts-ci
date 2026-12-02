import assert from "node:assert/strict";
import type { Page } from "@playwright/test";
import { scientificBenchmark } from "./scientific-benchmark";
export async function campaignData(page: Page, invalid = false) {
  const first = scientificBenchmark(),
    second = scientificBenchmark();
  second.campaign_id = "campaign-two";
  const result = second.results[0],
    values = second.matrix.rows[0]?.values["atv.cpu.direct"];
  assert(result && values);
  Object.assign(result, {
    numerical: "fail",
    timing: {},
    reason: "Energy mismatch",
    speedup: null,
    speedup_reason: "Numerical failure",
  });
  Object.assign(second.summary, { passed: 3, failed: 1, complete: false });
  values[0] = "water-1: fail; energy mismatch; ratio ineligible";
  if (invalid)
    Object.assign(second, { schema: "atomiverse.scientific-benchmark/2", passed: 999, failed: 0 });
  function published(b: typeof first, i: number) {
    return {
      snapshot_id: `benchmark-5-gh200-g1-${b.campaign_id}`,
      observation_id: b.campaign_id,
      path: `snapshots/atomiverse/benchmark/1/${b.campaign_id}.json`,
      record: "benchmark",
      profile: "gh200",
      generation: 1,
      repository: "MolCrafts/Atomiverse",
      commit: "abc123",
      producer: "atomiverse-benchmarks",
      timestamp: `2026-10-26T1${i}:00:00Z`,
      workflow_run: null,
    };
  }
  const entries = [published(first, 0), published(second, 1)] as const;
  await page.route("**/data/**", (route) => {
    const path = new URL(route.request().url()).pathname;
    if (path.endsWith("index-listing.json"))
      return route.fulfill({
        json: {
          indexes: ["index/atomiverse/benchmark.jsonl"],
          published: { atomiverse: entries[1].timestamp },
        },
      });
    if (path.endsWith("benchmark.jsonl"))
      return route.fulfill({
        contentType: "text/plain",
        body: entries.map((e) => JSON.stringify(e)).join("\n"),
      });
    const i = entries.findIndex((e) => path === `/data/${e.path}`);
    if (i < 0) return route.fulfill({ status: 404 });
    return route.fulfill({
      json: {
        payload: [first, second][i],
      },
    });
  });
}
