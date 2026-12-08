import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readdir, readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const root = new URL("../vendor/ui/", import.meta.url);
const lock = JSON.parse(await readFile(new URL("../package-lock.json", import.meta.url), "utf8"));
const metadata = JSON.parse(await readFile(new URL("provenance.json", root), "utf8"));
assert.deepEqual(Object.keys(metadata).sort(), ["baseCommit", "packages", "repository", "state"]);
assert.equal(metadata.repository, "https://github.com/MolCrafts/molcrafts-ui");
assert.equal(metadata.baseCommit, "b631552");
assert.equal(metadata.state, "uncommitted-working-tree");
// Resolve a public entry from each installed archive, using the dashboard’s runtime and conformance entries.
const expected = new Map([
  ["@molcrafts/ui", import.meta.resolve("@molcrafts/ui/react-error")],
  ["@molcrafts/ui-vega", import.meta.resolve("@molcrafts/ui-vega")],
  ["@molcrafts/ui-vega-lite", import.meta.resolve("@molcrafts/ui-vega-lite")],
  ["@molcrafts/ui-conformance", import.meta.resolve("@molcrafts/ui-conformance")],
]);
const archives = [];
for (const item of metadata.packages) {
  assert.deepEqual(Object.keys(item).sort(), ["file", "name", "sha256", "version"]);
  const entryURL = expected.get(item.name);
  assert.ok(expected.delete(item.name), `Duplicate or unexpected package: ${item.name}`);
  assert.equal(item.version, "0.2.0-alpha.0");
  assert.equal(item.file, `${item.name.slice(1).replace("/", "-")}-${item.version}.tgz`);
  archives.push(item.file);
  const archive = fileURLToPath(new URL(item.file, root));
  const bytes = await readFile(archive);
  assert.equal(createHash("sha256").update(bytes).digest("hex"), item.sha256);
  const installed = lock.packages[`node_modules/${item.name}`];

  assert.equal(installed.resolved, `file:vendor/ui/${item.file}`);
  assert.equal(
    installed.integrity,
    `sha512-${createHash("sha512").update(bytes).digest("base64")}`,
  );

  const entries = execFileSync("tar", ["-tzf", archive], { encoding: "utf8" }).trim().split("\n");
  const resolved = fileURLToPath(entryURL);
  const packageDir = fileURLToPath(new URL(`../node_modules/${item.name}/`, import.meta.url));
  assert.ok(
    resolved.startsWith(packageDir) &&
      entries.includes(`package/${resolved.slice(packageDir.length)}`),
  );
  const packedFile = (path) =>
    execFileSync("tar", ["-xOf", archive, `package/${path}`], { maxBuffer: 8 * 1024 * 1024 });
  const packed = JSON.parse(packedFile("package.json"));
  assert.deepEqual(installed.dependencies, packed.dependencies);
  assert.equal(packed.name, item.name);
  assert.equal(packed.version, item.version);
  assert.ok(installed.license, `Missing license in lockfile: ${item.name}`);
  assert.equal(packed.license, installed.license);
  assert.ok(entries.includes("package/LICENSE"));
  if (item.name !== "@molcrafts/ui-conformance") {
    for (const notice of ["NOTICE.md", "THIRD_PARTY_NOTICES.md"])
      assert.ok(entries.includes(`package/${notice}`));
  }
  for (const entry of entries)
    assert.ok(entry.startsWith("package/") && !entry.split("/").includes(".."));
  const exported = Object.values(packed.exports).flatMap((value) =>
    typeof value === "string" ? [value] : Object.values(value),
  );
  for (const path of [...exported, ...Object.values(packed.bin ?? {})])
    assert.ok(entries.includes(`package/${path.slice(2)}`));
  for (const entry of entries.filter(
    (path) => path.startsWith("package/dist/") || path.startsWith("package/src/"),
  )) {
    const path = entry.slice("package/".length);
    const actual = await readFile(new URL(`../node_modules/${item.name}/${path}`, import.meta.url));
    assert.deepEqual(
      actual,
      packedFile(path),
      `Installed ${item.name}/${path} differs from archive`,
    );
  }
  for (const [name, version] of Object.entries(packed.dependencies ?? {})) {
    assert.ok(!/^(?:file:|workspace:|link:)/.test(version));
    if (name.startsWith("@molcrafts/"))
      assert.equal(version, metadata.packages.find((pkg) => pkg.name === name)?.version);
  }
}
assert.equal(expected.size, 0);
assert.deepEqual(
  (await readdir(root)).filter((name) => name.endsWith(".tgz")).sort(),
  archives.sort(),
);
console.log(
  `Verified ${archives.length} packages from the working tree based on ${metadata.baseCommit}.`,
);
