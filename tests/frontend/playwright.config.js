import path from "node:path";
import { defineConfig } from "@playwright/test";
import { reports, root } from "./setup.js";

const external = process.env.TRACKLENS_UI_URL;
const port = process.env.CI_NODE_INDEX ? 5172 + Number(process.env.CI_NODE_INDEX) : 5173;
const localUrl = `http://127.0.0.1:${port}`;

export default defineConfig({
  testDir: ".",
  timeout: 45_000,
  workers: process.env.CI ? 2 : 4,
  globalSetup: "./setup.js",
  outputDir: path.join(reports, "browser-results"),
  reporter: [
    ["list"],
    ["junit", { outputFile: process.env.PLAYWRIGHT_JUNIT_OUTPUT_FILE ?? path.join(reports, "ui.xml") }],
    ["json", { outputFile: process.env.PLAYWRIGHT_JSON_OUTPUT_FILE ?? path.join(reports, "ui-results.json") }],
  ],
  use: {
    baseURL: external ?? localUrl,
    browserName: "chromium",
    locale: "en-GB",
    timezoneId: "UTC",
    actionTimeout: 15_000,
    navigationTimeout: 30_000,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    // Each mock owns its browser context and routes; balance shards per test.
    { name: "mock", fullyParallel: true, testMatch: "level2/*.spec.js", outputDir: path.join(reports, "browser-results/mock") },
    // The replay shares services and handshake files, so it stays serial.
    { name: "replay", workers: 1, testMatch: "level3/*.spec.js", outputDir: path.join(reports, "browser-results/replay") },
  ],
  webServer: external ? undefined : {
    command: `npm exec -- vite --host 127.0.0.1 --port ${port} --strictPort`,
    cwd: path.join(root, "src/frontend"),
    url: localUrl,
    reuseExistingServer: false,
    timeout: 30_000,
  },
});
