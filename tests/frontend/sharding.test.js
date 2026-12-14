import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

import { core, select } from "../../scripts/select-ui-tests.mjs";

const directory = path.dirname(fileURLToPath(import.meta.url));

function list(index, args = []) {
  const env = { ...process.env, CI: "true" };
  delete env.CI_NODE_INDEX;
  delete env.CI_NODE_TOTAL;
  delete env.TRACKLENS_UI_URL;
  if (index) Object.assign(env, { CI_NODE_INDEX: String(index), CI_NODE_TOTAL: "2" });
  return JSON.parse(execFileSync(process.execPath, [
    path.join(directory, "node_modules/@playwright/test/cli.js"),
    "test", "--project=mock", "--workers=2", "--list", "--reporter=json",
    ...(index ? [`--shard=${index}/2`] : []),
    ...args,
  ], { cwd: directory, env, encoding: "utf8" }));
}

function ids(report) {
  const result = [];
  function walk(suite) {
    for (const spec of suite.specs ?? []) {
      for (const project of spec.tests) result.push(`${spec.id}:${project.projectName}`);
    }
    for (const child of suite.suites ?? []) walk(child);
  }
  for (const suite of report.suites) walk(suite);
  return result;
}

test("two balanced shards cover every mock test exactly once with isolated output and servers", () => {
  const full = list();
  const first = list(1);
  const second = list(2);
  const all = ids(full);
  const split = [...ids(first), ...ids(second)];
  assert.ok(all.length > 0);
  assert.equal(new Set(split).size, split.length, "shards must not repeat tests");
  assert.deepEqual(split.toSorted(), all.toSorted(), "shards must retain full coverage");
  assert.ok(Math.abs(ids(first).length - ids(second).length) <= 1);
  assert.equal(first.config.workers, 2);
  assert.equal(second.config.workers, 2);
  assert.notEqual(first.config.webServer.url, second.config.webServer.url);
  for (const report of [first, second]) {
    const mock = report.config.projects.find((project) => project.name === "mock");
    const shard = report.config.shard.current;
    assert.ok(mock.outputDir.includes(`/ui/shard-${shard}/browser-results/mock`));
  }
});


test("spec-only changes select the complete changed spec", () => {
  const spec = "tests/frontend/level2/event-review.spec.js";
  assert.deepEqual(select([spec, "README.md"]), {
    files: ["event-review.spec.js"], core: [], runFast: false,
  });
  const fastSpec = path.posix.join(path.posix.dirname(spec), "../fast/components/grid.test.jsx");
  assert.equal(select([spec, fastSpec]).runFast, true);
  assert.equal(select([spec], () => false), null);
});

test("shared, unrelated or unknown inputs fall back to the full suite", () => {
  const spec = "tests/frontend/level2/event-review.spec.js";
  for (const shared of [
    "src/frontend/src/pages/Admin.jsx",
    "src/frontend/src/api.js",
    "src/frontend/src/pages/admin/NewEditor.jsx",
    "tests/frontend/helpers.js",
    "tests/data/mocks_data/ui/events.json",
    "scripts/test.yml",
  ]) {
    assert.equal(select([spec, shared]), null, shared);
  }
  assert.equal(select([]), null);
});

test("scoped test lists discover the shared flows and all selected feature tests", () => {
  const highSpeed = select(["config/defaults/high_speed.json"]);
  const gathering = select(["src/frontend/src/pages/admin/Gathering.jsx"]);
  assert.ok(highSpeed.runFast && gathering.runFast);
  assert.deepEqual(highSpeed.core, core);
  assert.deepEqual(gathering.core, core);

  const temporary = mkdtempSync(path.join(os.tmpdir(), "tracklens-ui-list-"));
  try {
    const filename = path.join(temporary, "test-list.txt");
    const files = highSpeed.files.map((file) => "level2/" + file);
    writeFileSync(filename, core.join("\n") + "\n");
    const smoke = ids(list(undefined, ["--test-list", filename]));
    assert.equal(smoke.length, core.length);

    writeFileSync(filename, [...files, ...highSpeed.core].join("\n") + "\n");
    const expected = new Set([...smoke, ...ids(list(undefined, files))]);
    const selected = ids(list(undefined, ["--test-list", filename]));
    assert.deepEqual(selected.toSorted(), [...expected].sort());
  } finally {
    rmSync(temporary, { recursive: true, force: true });
  }
});
