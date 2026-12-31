import { defineConfig } from "@rstest/core";

const root = import.meta.dirname;

/**
 * Tests for the pure layers: payload readers, record summaries, record → tab
 * resolution. Playwright exercises the rendered dashboard.
 */
export default defineConfig({
  root,
  source: { define: { MOLCI_DATA_BASE: JSON.stringify("./data") } },
  include: ["tests/**/*.test.ts"],
});
