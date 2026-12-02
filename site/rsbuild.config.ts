import { defineConfig } from "@rsbuild/core";
import { pluginReact } from "@rsbuild/plugin-react";
import { pluginMockServer } from "rspack-plugin-mock/rsbuild";
import { publishedDataDirectory } from "./published-data";
import { host, port } from "./server-address";

export default defineConfig(async ({ command, envMode }) => {
  const root = import.meta.dirname;
  const local = command === "dev" && envMode === "published";
  const mock = command === "dev" && !local;
  const dataBase = mock
    ? "./data"
    : local
      ? "."
      : "https://raw.githubusercontent.com/MolCrafts/molcrafts-ci/data";
  return {
    root,
    plugins: [
      pluginReact(),
      ...(mock ? [pluginMockServer({ cwd: root, dir: "mock", prefix: "/data" })] : []),
    ],
    source: {
      entry: { index: "./src/index.tsx" },
      define: { MOLCI_DATA_BASE: JSON.stringify(dataBase) },
    },
    html: { title: "MolCrafts CI", template: "./src/index.html" },
    output: { assetPrefix: "auto" },
    server: {
      host,
      port,
      strictPort: true,
      publicDir: local ? { name: await publishedDataDirectory(root), copyOnBuild: false } : false,
    },
  };
});
