import { describe, expect, it } from "@rstest/core";
import "@/plugins/builtins";
import { RECORDS } from "@/plugins/records";
import { pluginForRecord, pluginsFor } from "@/plugins/registry";

describe("registered record views", () => {
  it("offers the overview for a project without records", () => {
    expect(pluginsFor({ id: "molpy", records: [] }).map((p) => p.id)).toEqual(["overview"]);
  });
  it.each(RECORDS)("routes the published $record to $id", ({ record, id }) => {
    expect(pluginForRecord(record)?.id).toBe(id);
    expect(pluginsFor({ id: "molpy", records: [record] }).map((p) => p.id)).toEqual([
      "overview",
      id,
    ]);
  });
  it.each([
    "cov",
    "conv",
    "Tests",
    "test",
    "numerical",
  ])("does not claim unpublished spelling %s", (record) => {
    expect(pluginForRecord(record)).toBeUndefined();
  });
});
