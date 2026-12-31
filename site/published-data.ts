import { execFileSync } from "node:child_process";
import { access, mkdir, mkdtemp, rename, rm } from "node:fs/promises";
import path from "node:path";

export async function publishedDataDirectory(siteRoot: string) {
  const cache = path.join(siteRoot, ".cache");
  const data = path.join(cache, "published-data");
  try {
    await access(data);
    return data;
  } catch (error) {
    if (!(error instanceof Error && "code" in error && error.code === "ENOENT")) throw error;
  }

  await mkdir(cache, { recursive: true });
  const staging = await mkdtemp(path.join(cache, "download-"));
  try {
    execFileSync(
      "git",
      [
        "clone",
        "--branch",
        "data",
        "--single-branch",
        "--depth=1",
        "https://github.com/MolCrafts/molcrafts-ci.git",
        staging,
      ],
      { stdio: "inherit" },
    );
    await access(path.join(staging, "index-listing.json"));
    await rm(path.join(staging, ".git"), { recursive: true });
    await rename(staging, data);
    return data;
  } finally {
    await rm(staging, { recursive: true, force: true });
  }
}
