import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawn } from "node:child_process";
import { once } from "node:events";
import { createServer } from "node:http";
import { expect, test } from "@playwright/test";
import { root } from "../setup.js";

const scenario = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/ui/rule-save.json"), "utf8"));

test("41-276 browser_cross_origin_save @issue-183 @issue-387", async ({ page }) => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), "company1-rule-cors-"));
  // Serve a real document so Chromium correctly identifies its loopback origin.
  const document = createServer((_request, response) => {
    response.writeHead(200, { "Content-Type": "text/html" });
    response.end("<!doctype html><title>Rule CORS check</title>");
  });
  document.listen(0, "127.0.0.1");
  await once(document, "listening");
  const origin = `http://127.0.0.1:${document.address().port}`;
  // The real ASGI application, middleware and file store run. Its unrelated
  // database lifespan is disabled because this endpoint never queries the DB.
  // The rule routes answer 404 for a camera not in CAMERA_CONFIG (#387).
  const camera = path.join(root, "tests/data/mocks_data/ui/rule-save-camera.json");
  const server = spawn(process.env.PYTHON ?? path.join(root, ".venv/bin/python"), [
    "-m", "uvicorn", "company1.api.app:app", "--host", "127.0.0.1", "--port", "0", "--lifespan", "off",
  ], {
    cwd: root,
    env: { ...process.env, PYTHONPATH: path.join(root, "src/main/python"), RULES_DIR: directory, CAMERA_CONFIG: camera, CORS_ORIGINS: origin },
    stdio: ["ignore", "pipe", "pipe"],
  });
  let logs = "";
  let launchError;
  server.on("error", (error) => { launchError = error; });
  server.stdout.on("data", (data) => { logs += data; });
  server.stderr.on("data", (data) => { logs += data; });
  try {
    await expect.poll(() => {
      if (launchError) throw launchError;
      if (server.exitCode !== null) throw new Error(`Rule API exited: ${logs}`);
      return logs.match(/Uvicorn running on (http:\/\/127\.0\.0\.1:\d+)/)?.[1];
    }).toBeTruthy();
    const api = logs.match(/Uvicorn running on (http:\/\/127\.0\.0\.1:\d+)/)[1];
    expect(new URL(api).origin).not.toBe(origin);
    // Neither OPTIONS nor PUT is intercepted; Chromium enforces CORS.
    await page.goto(origin);
    const result = await page.evaluate(async ({ api, scenario }) => {
      const response = await fetch(`${api}/cameras/${scenario.camera_id}/rules/wrong_direction`, {
        method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(scenario.rule),
      });
      return { status: response.status, body: await response.json() };
    }, { api, scenario });
    expect(result).toEqual({ status: 200, body: { ...scenario.saved, warnings: [] } });
    const saved = JSON.parse(fs.readFileSync(path.join(directory, "default", `${scenario.camera_id}`, "wrong_direction.json"), "utf8"));
    expect(saved).toEqual(scenario.saved);
    await expect.poll(() => logs).toContain(`"OPTIONS /cameras/${scenario.camera_id}/rules/wrong_direction HTTP/1.1" 200`);
    await expect.poll(() => logs).toContain(`"PUT /cameras/${scenario.camera_id}/rules/wrong_direction HTTP/1.1" 200`);
  } finally {
    if (server.pid && server.exitCode === null) {
      const stopped = once(server, "exit");
      server.kill("SIGTERM");
      await stopped;
    }
    fs.rmSync(directory, { recursive: true, force: true });
    await new Promise((resolve) => document.close(resolve));
  }
});
