import { defineMock } from "rspack-plugin-mock/helper";
import type { IndexEntry } from "../src/lib/snapshot-data";
import fixtures from "./fixtures.json";

const entries: Record<string, IndexEntry[]> = fixtures.entries;
const snapshots: Record<string, unknown> = fixtures.snapshots;

export default defineMock([
  {
    url: "/data/index-listing.json",
    method: "GET",
    body: () => ({
      indexes: fixtures.indexes,
      published: fixtures.published,
    }),
  },
  {
    url: "/data/index/:project/:record.jsonl",
    method: "GET",
    response(req, res) {
      const rows = entries[`${req.params.project}/${req.params.record}`];
      res.statusCode = rows ? 200 : 404;
      res.setHeader("Content-Type", "application/x-ndjson; charset=utf-8");
      res.end(rows ? rows.map((row) => JSON.stringify(row)).join("\n") : "Not Found");
    },
  },
  {
    url: "/data/snapshots/:project/:record/:generation/:file",
    method: "GET",
    // Like the CDN: a missing body is a 404, not a 200 with an error in it.
    response(req, res) {
      const snapshot =
        snapshots[
          `snapshots/${req.params.project}/${req.params.record}/${req.params.generation}/${req.params.file}`
        ];
      res.statusCode = snapshot ? 200 : 404;
      res.setHeader("Content-Type", snapshot ? "application/json" : "text/plain");
      res.end(snapshot ? JSON.stringify(snapshot) : "Not Found");
    },
  },
]);
