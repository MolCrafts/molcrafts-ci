import { defineConfig } from "@playwright/test";

import { baseURL } from "./server-address";

export default defineConfig({
  testDir: "tests/browser",
  use: { baseURL },
  webServer: { command: "npm run dev", url: baseURL, reuseExistingServer: false },
});
