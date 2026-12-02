import { afterEach, describe, expect, it, rs } from "@rstest/core";
import { loadIndexListing, projectsFromListing } from "@/lib/index-data";
import { fetchRecordEntries, newestFirst, relativeTime, shortCommit } from "@/lib/snapshot-data";
import { entry } from "../fixtures/index-entry";

describe("fetchRecordEntries", () => {
  afterEach(() => {
    rs.restoreAllMocks();
  });

  it("reports a malformed line instead of showing incomplete history", async () => {
    rs.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(`${JSON.stringify(entry())}\n{broken\n`),
    );
    await expect(fetchRecordEntries("molpy", "tests")).rejects.toThrow("malformed index at line 2");
  });
  it("rejects a partial entry", async () => {
    rs.spyOn(globalThis, "fetch").mockResolvedValue(new Response('{"snapshot_id":"only"}'));
    await expect(fetchRecordEntries("molpy", "tests")).rejects.toThrow("malformed index at line 1");
  });
  it("reads the published entries", async () => {
    const rows = [entry(), entry({ snapshot_id: "new" })];
    rs.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(`${rows.map((row) => JSON.stringify(row)).join("\n")}\n`),
    );
    await expect(fetchRecordEntries("molpy", "tests")).resolves.toEqual(rows);
  });
});
describe("newestFirst", () => {
  it("orders dated entries newest first and keeps undated entries last, without mutating the index", () => {
    const rows = [
      entry({ timestamp: null }),
      entry(),
      entry({ timestamp: "2026-10-20T00:00:00Z" }),
    ];
    const before = [...rows];
    expect(newestFirst(rows)).toEqual([rows[2], rows[1], rows[0]]);
    expect(rows).toEqual(before);
  });
});
describe("shortCommit", () => {
  it("takes seven characters", () => {
    expect(shortCommit("c3d4e5f60718293a4b5c6d7e8f901234")).toBe("c3d4e5f");
  });

  it("shows a dash rather than an empty cell", () => {
    expect(shortCommit(undefined)).toBe("—");
  });
});

describe("relativeTime", () => {
  const now = new Date("2026-09-20T12:00:00Z");

  it("scales the unit to the age", () => {
    expect(relativeTime("2026-09-20T11:30:00Z", now)).toBe("30 min ago");
    expect(relativeTime("2026-09-20T09:00:00Z", now)).toBe("3 h ago");
    expect(relativeTime("2026-09-10T12:00:00Z", now)).toBe("10 d ago");
  });

  it("returns the raw value rather than NaN when it cannot parse", () => {
    expect(relativeTime("not a date", now)).toBe("not a date");
    expect(relativeTime(undefined, now)).toBe("—");
  });
});

describe("projectsFromListing", () => {
  it("groups published index paths into projects and records", () => {
    const projects = projectsFromListing({
      published: {},
      indexes: ["index/molpy/tests.jsonl", "index/molpy/coverage.jsonl", "index/molrs/tests.jsonl"],
    });
    expect(projects).toEqual([
      { id: "molpy", records: ["coverage", "tests"] },
      { id: "molrs", records: ["tests"] },
    ]);
  });

  it("orders projects by newest published timestamp first", () => {
    const projects = projectsFromListing({
      indexes: ["index/molpy/tests.jsonl", "index/molrs/tests.jsonl", "index/alpha/tests.jsonl"],
      published: {
        molpy: "2026-09-20T10:00:00Z",
        molrs: "2026-09-21T10:00:00Z",
      },
    });
    expect(projects.map((p) => p.id)).toEqual(["molrs", "molpy", "alpha"]);
  });

  it.each([
    "README.md",
    "data/index/x/y.jsonl",
    "./index/x/y.jsonl",
    "index/x",
  ])("rejects invalid index path %s", (path) => {
    expect(() => projectsFromListing({ indexes: [path], published: {} })).toThrow(path);
  });
});

describe("loadIndexListing", () => {
  afterEach(() => {
    rs.restoreAllMocks();
  });
  it.each([
    { indexes: [] },
    { published: {} },
    { indexes: [], published: [] },
  ])("reports a malformed listing", async (listing) => {
    rs.spyOn(globalThis, "fetch").mockResolvedValue(Response.json(listing));
    await expect(loadIndexListing()).rejects.toThrow("Invalid index listing");
  });
});
