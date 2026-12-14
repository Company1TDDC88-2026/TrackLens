import path from "node:path";
import { fileURLToPath } from "node:url";
import { defineConfig } from "@playwright/test";

const root = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../..",
);

export default defineConfig({
  testDir: "./status",
  workers: 1,
  outputDir: path.join(root, "reports/browser-results/status"),
  reporter: [
    ["list"],
    ["junit", { outputFile: path.join(root, "reports/deploy-status-ui.xml") }],
  ],
  use: {
    browserName: "chromium",
    headless: true,
    channel: process.env.PLAYWRIGHT_CHANNEL,
  },
});
