import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const specPrefix = "tests/frontend/level2/";
const specPath = /^tests\/frontend\/level2\/([a-z0-9-]+\.spec\.js)$/;

export const core = [
  "level2/camera-select.spec.js › 42-215 unsaved_edits_ask_before_switching_camera @issue-347",
  "level2/enabled-rules.spec.js › drafts_stay_separate_and_successful_save_updates_status (wrong_direction) @issue-664 @issue-697",
  "level2/rule-delete.spec.js › 45-27 cancel_or_escape_sends_no_request_and_keeps_the_editor @issue-410 (wrong_direction, Cancel)",
  "level2/rule-delete.spec.js › 45-28 confirming_deletes_only_the_shown_type @issue-410 (wrong_direction)",
  "level2/grid-selection.spec.js › 41-221 source_cells_emit_zero_based_indices_and_clear_independently @issue-107",
  "level2/event-review.spec.js › 42-153 mark_as_reviewed_sends_one_put_and_shows_the_answer @issue-265",
];

const featureSpecs = new Map([
  ["src/frontend/src/pages/admin/Gathering.jsx", ["gathering-settings", "enabled-rules", "clear-all-rules"]],
  ["src/frontend/src/pages/admin/LongDwell.jsx", ["long-dwell", "statistics", "enabled-rules", "rule-delete"]],
  ["src/frontend/src/pages/admin/ManDown.jsx", ["man-down-form", "man-down-save", "man-down-events", "enabled-rules"]],
  ["src/frontend/src/pages/admin/Tailgating.jsx", ["tailgating-zone", "tailgating-passage", "tailgating-statistical", "enabled-rules", "clear-all-rules"]],
  ["config/defaults/tailgating.json", ["tailgating-zone", "tailgating-passage", "tailgating-statistical", "enabled-rules", "clear-all-rules"]],
  ["config/defaults/high_speed.json", ["high-speed-settings", "high-speed-readiness", "high-speed-save-feedback", "high-speed-events", "events-filters"]],
]);

// A path that cannot be classified, including deletions and the source half of
// a rename, requires the full suite. Spec-only changes select whole files.
export function select(paths, exists = (file) => existsSync(root + file)) {
  const files = new Set();
  let scoped = false;
  let runFast = false;

  for (const file of paths) {
    if (file.startsWith("docs/") || /^[^/]+\.md$/.test(file)) continue;
    if (file.startsWith("tests/frontend/fast/")) {
      runFast = true;
      continue;
    }
    const spec = specPath.exec(file);
    if (spec && exists(file)) {
      files.add(spec[1]);
      continue;
    }
    const feature = featureSpecs.get(file);
    if (!feature || !exists(file)) return null;
    scoped = true;
    runFast = true;
    for (const name of feature) files.add(name + ".spec.js");
  }

  if (!files.size || [...files].some((file) => !exists(specPrefix + file))) return null;
  return { files: [...files].sort(), core: scoped ? core : [], runFast };
}

function git(...args) {
  return execFileSync("git", args, { cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"] });
}

function changedPaths(env) {
  const base = env.CI_MERGE_REQUEST_DIFF_BASE_SHA;
  if (env.CI_PIPELINE_SOURCE !== "merge_request_event" ||
      env.CI_MERGE_REQUEST_EVENT_TYPE !== "detached" ||
      !/^[0-9a-f]{40}$/.test(base ?? "")) return [];
  try {
    try {
      git("cat-file", "-e", base + "^{commit}");
    } catch {
      git("fetch", "--no-tags", "--depth=1", "origin", base);
    }
    return git("diff", "--name-only", "-z", "--no-renames", base, "HEAD", "--")
      .split("\0").filter(Boolean);
  } catch {
    console.log("Could not read the MR diff. Running the full UI suite.");
    return [];
  }
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const selection = select(changedPaths(process.env));
  if (selection) {
    const reports = root + "reports/ui/";
    mkdirSync(reports, { recursive: true });
    const entries = [...selection.files.map((file) => "level2/" + file), ...selection.core];
    writeFileSync(reports + "test-list.txt", entries.join("\n") + "\n");
    if (!selection.runFast) writeFileSync(reports + "playwright-only", "");
    console.log("Selected Playwright tests:\n" + entries.join("\n"));
  }
}
