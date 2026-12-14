import { defineConfig } from "vitest/config";
import appConfig from "../../../src/frontend/vite.config.js";

export default defineConfig({
  plugins: appConfig.plugins,
  resolve: { dedupe: ["react", "react-dom"] },
  test: {
    environment: "jsdom",
    setupFiles: ["./setup.js"],
    include: ["{components,unit}/**/*.test.{js,jsx}"],
    maxWorkers: 2,
  },
});
