import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { expect, test } from "@playwright/test";

const root = path.resolve(
  path.dirname(fileURLToPath(import.meta.url)),
  "../../..",
);
// These snapshots describe fixture evidence, independent of the hosting CI job.
const fixtureEnv = Object.fromEntries(
  Object.entries(process.env).filter(
    ([key]) => !key.startsWith("CI") && key !== "APPLICATION_CHECKS",
  ),
);
let output;
let url;
let groupedUrl;
let progressScenarios;

function snapshotUrl(name, update) {
  const report = JSON.parse(fs.readFileSync(path.join(output, "summary.json"), "utf8"));
  update(report);
  const embedded = JSON.stringify(report).replaceAll("<", "\\u003c");
  const html = fs.readFileSync(path.join(output, "index.html"), "utf8").replace(/(<script id="status-data" type="application\/json">)[\s\S]*?(<\/script>)/, (_, start, end) => `${start}${embedded}${end}`);
  const target = path.join(output, `${name}.html`);
  fs.writeFileSync(target, html);
  return pathToFileURL(target).href;
}

test.beforeAll(() => {
  output = fs.mkdtempSync(path.join(os.tmpdir(), "company1-status-"));
  execFileSync(
    process.env.PYTHON || "python3",
    [
      "scripts/deploy_status.py",
      "--reports",
      "tests/data/mocks_data/deploy-status/overview",
      "--output",
      output,
    ],
    {
      cwd: root,
      env: fixtureEnv,
    },
  );
  url = pathToFileURL(path.join(output, "index.html")).href;
  const summary = JSON.parse(fs.readFileSync(path.join(output, "summary.json"), "utf8"));
  const fixture = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/deploy-status/issues.json"), "utf8"));
  summary.issueMetadata.items = Object.values(fixture.rows).map((row) => ({
    iid: String(row.iid), title: row.title, owner: row.assignees.map((person) => `@${person.username}`).join(", ") || null,
    impact: null, nextStep: null, issueState: row.state, url: row.web_url,
  }));
  summary.tests.find((test) => test.id === fixture.multiIssueTest).issues = fixture.multiIssues;
  for (const annotation of fixture.annotations) {
    const issue = summary.issueMetadata.items.find((item) => item.iid === annotation.iid);
    issue.impact = annotation.impact;
    issue.nextStep = annotation.nextStep;
    issue.annotation = { state: "available", provenance: { source: "config/deploy-status-features.json#/issueAnnotations/320", commit: annotation.commit, observedAt: annotation.observedAt }, evidenceSource: { source: annotation.source, commit: annotation.commit } };
  }
  const embedded = JSON.stringify(summary).replaceAll("<", "\\u003c");
  const groupedHtml = fs.readFileSync(path.join(output, "index.html"), "utf8").replace(
    /(<script id="status-data" type="application\/json">)[\s\S]*?(<\/script>)/,
    (_, start, end) => `${start}${embedded}${end}`,
  );
  fs.writeFileSync(path.join(output, "grouped.html"), groupedHtml);
  groupedUrl = pathToFileURL(path.join(output, "grouped.html")).href;
  progressScenarios = JSON.parse(execFileSync(process.env.PYTHON || "python3", ["tests/data/mocks_data/deploy-status/progress_scenarios.py"], { cwd: root, env: fixtureEnv, encoding: "utf8" }));
});

test.afterAll(() => {
  if (output) fs.rmSync(output, { recursive: true, force: true });
});

test("offline snapshot preserves counts and displays unknown reports", async ({
  page,
}) => {
  const external = [];
  page.on("request", (request) => {
    if (/^https?:/.test(request.url())) external.push(request.url());
  });
  await page.goto(url);
  await expect(page.locator(".metric strong")).toHaveText([
    "2",
    "1",
    "0",
    "1",
    "1",
    "1",
    "0",
  ]);
  await expect(page.locator("#test-list article")).toHaveCount(3);
  await expect(page.locator("#completeness")).toContainText("Partial results");
  await expect(page.locator("#sources .badge.missing")).toHaveCount(7);
  expect(external).toEqual([]);
  expect(await page.evaluate(() => window.statusInjected)).toBeUndefined();
  await expect(page.locator("#test-list img")).toHaveCount(0);
});

test("landing chart preserves totals and drills into exact outcomes with fresh filters", async ({ page }) => {
  await page.goto(url);
  await expect(page.locator("#result-chart")).toHaveText("6reported tests");
  await expect(page.locator("#result-legend .legend-item strong")).toHaveText(["2", "1", "1", "1", "1"]);
  await page.getByLabel("Search tests or issues").fill("#280");
  await page.getByLabel("Component", { exact: true }).selectOption("ct2");
  await page.locator("#result-legend .passed").focus();
  await page.keyboard.press("Enter");
  await expect(page.getByLabel("Search tests or issues")).toHaveValue("");
  await expect(page.getByLabel("Component", { exact: true })).toHaveValue("all");
  await expect(page.getByLabel("Result", { exact: true })).toHaveValue("passed");
  await expect(page.locator("#result-count")).toContainText("2 of 6 unique reported tests");
  await expect(page.locator("#work-heading")).toBeFocused();
  await page.locator(".work-total.unexpected").click();
  await expect(page.locator("#result-count")).toContainText("2 of 6 unique reported tests");
  await expect(page.getByLabel("Result", { exact: true })).toHaveValue("unexpected");
  await page.locator(".work-total.xfailed").click();
  await expect(page.locator("#result-count")).toContainText("1 of 6 unique reported tests");
});

test("work preview opens the selected issue and retains unique shared-test totals", async ({ page }) => {
  await page.goto(groupedUrl);
  await expect(page.locator("#work-preview")).toContainText("Reproduce the fictional buffer boundary");
  await expect(page.locator("#work-preview img")).toHaveCount(0);
  await expect(page.locator(".work-total.xfailed strong")).toHaveText("1");
  await page.locator("#work-preview .work-link").filter({ hasText: "#320" }).click();
  await expect(page.getByLabel("Search tests or issues")).toHaveValue("#320");
  await expect(page.locator('#test-list [data-issue="320"]')).toHaveAttribute("open", "");
  await expect(page.locator("#result-count")).toContainText("1 of 6 unique reported tests");
  await expect(page.locator("#work-preview")).toContainText("1 test without an issue");
  expect(await page.evaluate(() => window.statusInjected)).toBeUndefined();
});

test("feature bars include missing checks and keep staging verification separate", async ({ page }) => {
  const featureOutput = path.join(output, "visual-features");
  execFileSync(process.env.PYTHON || "python3", [
    "scripts/deploy_status.py", "--reports", "tests/data/mocks_data/deploy-status/overview", "--output", featureOutput,
    "--feature-config", "tests/data/mocks_data/deploy-status/visual-features.json",
  ], { cwd: root, env: fixtureEnv });
  await page.goto(pathToFileURL(path.join(featureOutput, "index.html")).href);
  const feature = page.locator('[data-feature="fictional-video"]');
  await expect(feature.locator(".check-count")).toHaveText("1/3selected checks passed");
  await expect(feature.locator(".feature-progress")).toContainText("2 reported · 1 missing");
  await expect(feature.locator(".feature-levels")).toHaveText("Selected evidence: L1");
  await expect(page.locator(".verification-stat strong")).toHaveText(["0/1", "0/1", "1/1"]);
  await expect(feature.locator(".segment")).toHaveCount(3);
  await expect(feature.locator(".feature-states")).toContainText("Not verified");
  await expect(page.locator("#feature-map-summary")).toHaveText("1 feature area · 0 with a recorded staging pass");
  await feature.locator("summary").click();
  await expect(feature).toContainText("Missing selected check:");
  await expect(feature.locator("article")).toHaveCount(2);
  await expect(feature.locator(".feature-pending")).toContainText("1 linked check needs attention");
  await feature.locator(".feature-pending a").click();
  await expect(page.getByLabel("Search tests or issues")).toHaveValue("#280");
  await expect(page.locator('#test-list [data-issue="280"]')).toHaveAttribute("open", "");
  await expect(page.locator("#evidence-levels")).toContainText("Not activated in CI");
});

test("landing evidence stays unknown for documentation-only and legacy snapshots", async ({ page }) => {
  await page.goto(snapshotUrl("empty-landing", (report) => {
    report.tests = [];
    report.counts = null;
    for (const source of report.sources) source.state = "not_required";
    delete report.features;
  }));
  await expect(page.locator("#result-chart")).toHaveText("—reported tests");
  await expect(page.locator("#result-legend")).toContainText("No test results reported");
  await expect(page.locator("#work-preview")).toContainText("Pending work is unknown");
  await expect(page.locator("#evidence-levels")).toContainText("Not required");
  await expect(page.locator("#features")).toContainText("Feature register unavailable");
});

test("feature filters distinguish missing evidence, pending work and version-bound staging passes", async ({ page }) => {
  const fixturePath = "tests/data/mocks_data/deploy-status/feature-filters.json";
  const fixture = JSON.parse(fs.readFileSync(path.join(root, fixturePath), "utf8"));
  const featureOutput = path.join(output, "filter-features");
  execFileSync(process.env.PYTHON || "python3", [
    "scripts/deploy_status.py", "--reports", "tests/data/mocks_data/deploy-status/overview", "--output", featureOutput,
    "--feature-config", fixturePath,
  ], { cwd: root, env: fixtureEnv });
  const featureReport = JSON.parse(fs.readFileSync(path.join(featureOutput, "summary.json"), "utf8"));
  await page.goto(snapshotUrl("filtered-features", (report) => {
    report.features = featureReport.features;
    report.operations.checkedDeployment = { commit: fixture.fixture.deploymentCommit, environment: "staging" };
    report.features.items[0].stagingVerification = { state: "passed", provenance: { commit: fixture.fixture.deploymentCommit } };
    report.features.items[1].stagingVerification = { state: "passed", provenance: { commit: fixture.fixture.earlierCommit } };
  }));
  const filters = page.getByRole("group", { name: "Filter feature areas" });
  const pending = page.locator('[data-feature="fictional-pending"]');
  const embedded = await page.locator("#status-data").textContent();
  await expect(page.locator(".verification-stat strong")).toHaveText(["1/3", "1/3", "1/3"]);
  await filters.getByRole("button", { name: "Linked pending 1", exact: true }).focus();
  await page.keyboard.press("Enter");
  await expect(filters.getByRole("button", { name: "Linked pending 1", exact: true })).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".feature-card:visible")).toHaveCount(1);
  await expect(pending).toBeVisible();
  await pending.locator("summary").click();
  await filters.getByRole("button", { name: "Missing check evidence 1", exact: true }).click();
  await expect(page.locator(".feature-card:visible")).toHaveCount(1);
  await expect(page.locator('[data-feature="fictional-missing"]')).toBeVisible();
  await filters.getByRole("button", { name: "No staging pass 2", exact: true }).click();
  await expect(page.locator(".feature-card:visible")).toHaveCount(2);
  await expect(page.locator('[data-feature="fictional-passing"]')).toBeHidden();
  await expect(page.locator("#feature-filter-count")).toHaveText("2 of 3 areas shown");
  await filters.getByRole("button", { name: "All areas 3", exact: true }).click();
  await expect(pending.locator("details")).toHaveAttribute("open", "");
  expect(await page.locator("#status-data").textContent()).toBe(embedded);
});

test("feature filters recover from empty matches and keep unknown pending counts explicit", async ({ page }) => {
  await page.goto(snapshotUrl("no-linked-pending", (report) => {
    for (const feature of report.features.items) feature.issues = [];
  }));
  await page.locator('[data-filter="pending"]').click();
  await expect(page.locator("#feature-empty")).toBeVisible();
  await page.getByRole("button", { name: "Show all areas", exact: true }).click();
  await expect(page.locator(".feature-card:visible")).toHaveCount(6);
  await expect(page.locator('[data-filter="all"]')).toBeFocused();
  await page.goto(snapshotUrl("unknown-map-pending", (report) => {
    report.tests = [];
    report.counts = null;
  }));
  await expect(page.locator(".verification-stat.pending strong")).toHaveText("—");
  await expect(page.locator('[data-filter="pending"]')).toBeDisabled();
  await page.goto(snapshotUrl("empty-map-register", (report) => { report.features.items = []; }));
  await expect(page.locator("#feature-toolbar")).toBeHidden();
  await expect(page.locator("#verification-overview")).toContainText("No feature areas are registered");
  await expect(page.locator("#verification-overview")).not.toContainText("0/0");
});

test("landing and expanded feature blocks fit narrow and desktop viewports", async ({ page }) => {
  for (const width of [320, 390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await page.goto(groupedUrl);
    await page.locator("#features .feature-card summary").first().click();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    for (const selector of [".landing-grid", "#features", "#evidence-levels"]) {
      expect(await page.locator(selector).evaluate((node) => node.scrollWidth <= node.clientWidth)).toBe(true);
    }
    await page.locator("#features .feature-card summary").first().press("Space");
    await expect(page.locator("#features .feature-card details").first()).not.toHaveAttribute("open");
  }
});

test("overview follows the decision order and keyboard navigation reaches expandable details", async ({ page }) => {
  await page.goto(url);
  expect(await page.locator("main > section[id]").evaluateAll((sections) => sections.map((section) => section.id))).toEqual(["current", "feature-section", "sprint-section", "progress-section", "blockers", "system-section", "operations", "nightly-section", "technical"]);
  await expect(page.getByRole("navigation", { name: "Overview sections" }).getByRole("link")).toHaveCount(9);
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to overview" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("main")).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Explore all evidence ↗" })).toBeFocused();
  await page.locator(".deployment-details > summary").focus();
  expect(await page.locator(".deployment-details > summary").evaluate((node) => getComputedStyle(node).outlineStyle)).not.toBe("none");
  await page.keyboard.press("Enter");
  await expect(page.locator(".deployment-details")).toHaveAttribute("open", "");
  const technical = page.locator("#technical > details").first();
  await technical.locator(":scope > summary").focus();
  await page.keyboard.press("Space");
  await expect(technical).toHaveAttribute("open", "");
  await expect(page.locator("#metrics")).toBeVisible();
  await expect(technical).toContainText("Level 4 (manual human acceptance) is not activated");
});

const nightlySample = () => JSON.parse(fs.readFileSync(path.join(root, "tests/data/samples_data/nightly/nightly-history.json"), "utf8"));

test("47-QA-5 nightly_rows_show_one_line_per_nfr_and_hide_the_smoke_measure @issue-1073", async ({ page }) => {
  await page.goto(url);
  await expect(page.locator("#nightly")).toHaveText("No nightly run recorded yet.");
  const nightly = JSON.parse(fs.readFileSync(path.join(root, "tests/data/expected_results/nightly/nightly.json"), "utf8"));
  const external = [];
  page.on("request", (request) => { if (/^https?:/.test(request.url())) external.push(request.url()); });
  await page.goto(snapshotUrl("nightly", (report) => { report.nightly = nightly; }));
  await expect(page.locator(".nightly-summary")).toHaveText("1 of 2 requirements met their target last night");
  const rows = page.locator("#nightly .nightly-row");
  await expect(rows).toHaveCount(2);
  await expect(rows.nth(0).locator(".nightly-requirement")).toHaveText("NFR-001");
  await expect(rows.nth(0).locator(".nightly-name")).toHaveText("Notification latencyW-T 47-1 · latency");
  await expect(rows.nth(0).locator(".nightly-status .badge")).toHaveText("Met");
  await expect(rows.nth(1).locator(".nightly-requirement")).toHaveText("NFR-002");
  await expect(rows.nth(1).locator(".nightly-status .badge")).toHaveText("Missed");
  await expect(rows.nth(1).locator(".nightly-headline")).toHaveText("Clip latency p95: 15.8 s");
  await expect(page.locator("#nightly")).not.toContainText("Nightly pipeline ran");
  await expect(page.locator("#nightly")).not.toContainText("Replay runs completed");
  await expect(page.locator("#nightly .notice")).toHaveText([
    "Suite capacity has no results this night: Missing report",
    "Suite fuzz has no results this night: Invalid report",
  ]);
  await expect(page.locator("#nightly").getByRole("link", { name: "Nightly pipeline ↗" })).toHaveAttribute("href", nightly.pipeline.url);
  expect(external).toEqual([]);
});

test("47-QA-6 nightly_details_open_the_table_with_trend_only_and_info_texts @issue-1073", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(snapshotUrl("nightly-history", (report) => { report.nightly = nightlySample(); }));
  const rows = page.locator("#nightly .nightly-row");
  await expect(rows.locator(".nightly-requirement")).toHaveText(["NFR-001", "NFR-002", "NFR-004"]);
  await expect(rows.locator(".nightly-status .badge")).toHaveText(["Met", "Missed", "Met"]);
  await expect(rows.locator(".nightly-headline")).toHaveText(["max 0.712 s · target <= 1 s", "max 2.101 s · target <= 2 s", "4 of 4 targets met"]);
  const clip = rows.nth(1);
  const toggle = clip.getByRole("button", { name: "Show details" });
  const details = page.locator("#nightly-nfr-002-details");
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  expect(await details.evaluate((node) => node.inert)).toBe(true);
  await toggle.click();
  await expect(clip.getByRole("button", { name: "Hide details" })).toHaveAttribute("aria-expanded", "true");
  expect(await details.evaluate((node) => node.inert)).toBe(false);
  const table = details.locator("tbody tr");
  await expect(table.locator("td:first-child .nightly-measure > span")).toHaveText(["Clip latency p50", "Clip latency p95", "Clip latency max", "Clips measured"]);
  await expect(table.locator("td:last-child")).toHaveText(["Trend only", "Trend only", "Missed", "Met"]);
  await expect(page.locator("#nightly")).not.toContainText("No target");
  await expect(table.nth(0).locator(".nightly-key.p50")).toHaveCount(1);
  await expect(details.locator(".footnote")).toContainText("n/m in the chart means not measured");
  const why = table.nth(1).getByRole("button", { name: "What is Clip latency p95?" });
  await why.click();
  await expect(why).toHaveAttribute("aria-expanded", "true");
  await expect(table.nth(1).locator(".nightly-explain strong")).toHaveText(["What it shows", "Why it is measured"]);
  await expect(table.nth(1).locator(".nightly-explain")).toContainText("If p95 climbs toward the target while max still passes");
  await table.nth(2).getByRole("button", { name: "What is Clip latency max?" }).click();
  await expect(table.nth(2).locator(".nightly-explain")).toHaveText(/^The slowest of the 30 events\. NFR-002 requires every clip within 2 s/);
  await expect(table.nth(2).locator(".nightly-explain strong")).toHaveCount(0);
  await clip.getByRole("button", { name: "Hide details" }).click();
  await expect(toggle).toHaveAttribute("aria-expanded", "false");
  expect(await details.evaluate((node) => node.inert)).toBe(true);
});

test("48-QA-3 nightly_header_info_shows_the_nfr_statement @issue-1191", async ({ page }) => {
  const requirements = JSON.parse(fs.readFileSync(path.join(root, "tests/data/samples_data/nightly/nfr-requirements.json"), "utf8"));
  await page.goto(snapshotUrl("nightly-requirements", (report) => { report.nightly = { ...nightlySample(), requirements }; }));
  const rows = page.locator("#nightly .nightly-row");
  await expect(rows.locator(".nightly-requirement")).toHaveText(["NFR-001", "NFR-002", "NFR-004"]);
  const clip = rows.nth(1);
  const info = clip.getByRole("button", { name: "What does NFR-002 require?" });
  const statement = page.locator("#nightly-nfr-002-statement");
  await expect(info).toHaveAttribute("aria-expanded", "false");
  await expect(info).toHaveAttribute("aria-controls", "nightly-nfr-002-statement");
  await expect(statement).toBeHidden();
  await info.click();
  await expect(info).toHaveAttribute("aria-expanded", "true");
  await expect(statement).toBeVisible();
  await expect(statement).toHaveText(requirements["NFR-002"]);
  await expect(statement.locator("strong")).toHaveCount(0);
  await info.click();
  await expect(info).toHaveAttribute("aria-expanded", "false");
  await expect(statement).toBeHidden();
  // NFR-004 has no statement in the fixture, so its row has no header button.
  await expect(rows.nth(2).locator(".nightly-id .info")).toHaveCount(0);
  await expect(rows.nth(0).locator(".nightly-id .info")).toHaveCount(1);
});

test("47-QA-7 nightly_chart_shows_each_night_on_hover_and_keyboard @issue-1073", async ({ page }) => {
  await page.goto(snapshotUrl("nightly-history", (report) => { report.nightly = nightlySample(); }));
  const clip = page.locator("#nightly .nightly-chart").nth(1);
  const value = page.locator("#nightly-nfr-002-value");
  await expect(value).toBeHidden();
  await clip.focus();
  await expect(value).toContainText("Missed");
  await expect(value).toContainText("max 2.101 s");
  await expect(value).toContainText("p95 1.46 s");
  await clip.press("Home");
  await expect(value).toContainText("Met");
  for (let night = 0; night < 4; night += 1) await clip.press("ArrowRight");
  await expect(value).toContainText("No values recorded this night");
  await clip.press("Escape");
  await expect(value).toBeHidden();
  const box = await clip.boundingBox();
  await page.mouse.move(box.x + box.width - 1, box.y + box.height / 2);
  await expect(value).toContainText("max 2.101 s");
  const capacity = page.locator("#nightly .nightly-chart").nth(2);
  await capacity.focus();
  await capacity.press("Home");
  for (let night = 0; night < 8; night += 1) await capacity.press("ArrowRight");
  await expect(page.locator("#nightly-nfr-004-value")).toContainText("Missed: Track updates dropped");
});

// The nightly sample plus three stress dimensions over its last six nights (nightly-stress.json: each night's values
// by name, {} = nothing recorded). The third of them recorded nothing; the ten nights before them predate the suite.
const stressSample = () => {
  const report = nightlySample();
  const stress = JSON.parse(fs.readFileSync(path.join(root, "tests/data/samples_data/nightly/nightly-stress.json"), "utf8"));
  report.metrics.push(...stress.metrics);
  for (const { measuredAt, values } of stress.nights) {
    const night = report.history.find((entry) => entry.measuredAt === measuredAt);
    night.metrics.push(...Object.entries(values).map(([name, value]) => ({ suite: "stress", name, value, met: null })));
  }
  return report;
};

test("49-QA-33 nightly_stress_rows_group_each_dimension_with_its_limit @issue-1303", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(snapshotUrl("nightly-stress", (report) => { report.nightly = stressSample(); }));
  // The NFR rows are as before: stress is taken out of NFR-004.
  const nfr = page.locator("#nightly .nightly-rows:not(.stress-rows) .nightly-row");
  await expect(nfr.locator(".nightly-requirement")).toHaveText(["NFR-001", "NFR-002", "NFR-004"]);
  await expect(nfr.locator(".nightly-headline")).toHaveText(["max 0.712 s · target <= 1 s", "max 2.101 s · target <= 2 s", "4 of 4 targets met"]);
  await expect(page.locator(".nightly-summary")).toHaveText("2 of 3 requirements met their target last night");
  await nfr.nth(2).getByRole("button", { name: "Show details" }).click();
  await expect(page.locator("#nightly-nfr-004-details tbody tr")).toHaveCount(7);
  await expect(page.locator("#nightly-nfr-004-details")).not.toContainText("level held");
  // One stress row per dimension, in the report's order.
  await expect(page.locator("#nightly .stress-group h3")).toHaveText("Stress (NFR-004)");
  const stress = page.locator("#nightly .stress-rows .nightly-row");
  await expect(stress.locator(".nightly-name h3")).toHaveText(["Replay speed", "Cameras", "UI users"]);
  await expect(stress.locator(".nightly-requirement")).toHaveText(["NFR-004", "NFR-004", "NFR-004"]);
  await expect(stress.locator(".nightly-status .nightly-trend")).toHaveText(["Trend only", "Trend only", "Trend only"]);
  await expect(stress.locator(".nightly-status .badge")).toHaveCount(0);
  await expect(stress.locator(".nightly-headline")).toHaveText([
    "Held 5x · time budget ran out at 10x",
    "Held 4 cameras · broke at 8 cameras (clip latency, schedule lag)",
    "Held 25 users · every level held",
  ]);
  const cameras = stress.nth(1);
  await cameras.getByRole("button", { name: "Show details" }).click();
  const details = page.locator("#nightly-stress-cameras-details");
  await expect(details.locator("td:first-child .nightly-measure > span")).toHaveText(["Cameras: highest level held", "Cameras: first level broken"]);
  await expect(details.locator("td:nth-child(2)")).toHaveText(["4 cameras", "8 cameras"]);
  await expect(details.locator("td:last-child")).toHaveText(["Trend only", "Trend only"]);
  await expect(details.locator(".footnote")).toContainText("The chart shows the highest level held each night");
  await expect(cameras.locator(".nightly-legend")).toHaveCount(0);
  // The (i) by each dimension's name says in one sentence what it measures.
  const measures = cameras.getByRole("button", { name: "What does Cameras measure?" });
  await expect(page.locator("#nightly-stress-cameras-measures")).toBeHidden();
  await measures.click();
  await expect(measures).toHaveAttribute("aria-expanded", "true");
  await expect(page.locator("#nightly-stress-cameras-measures")).toHaveText("Stress testing for different numbers of cameras.");
  await expect(stress.nth(2).getByRole("button", { name: "What does UI users measure?" })).toHaveAttribute("aria-controls", "nightly-stress-ui-users-measures");
  // The floating charts move on the next ResizeObserver callback, so wait for the layout to settle.
  for (const width of [320, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
});

test("49-QA-34 nightly_stress_chart_shows_held_broken_and_unmeasured_nights @issue-1303", async ({ page }) => {
  await page.goto(snapshotUrl("nightly-stress", (report) => { report.nightly = stressSample(); }));
  const charts = page.locator("#nightly .stress-rows .nightly-chart");
  const cameras = charts.nth(1);
  // Only the highest level held is drawn, as sloped lines, from the first recorded night; 18 Nov recorded nothing (n/m).
  await expect(cameras.locator("circle.nightly-dot.over, circle.nightly-dot.budget")).toHaveCount(0);
  await expect(cameras.locator("text", { hasText: "n/m" })).toHaveCount(1);
  await expect(cameras.locator("text.nightly-axis", { hasText: "cameras" })).toHaveText(["2 cameras", "4 cameras"]);
  const lines = await cameras.locator("path.nightly-line.held").evaluateAll((paths) => paths.map((line) => line.getAttribute("d")));
  expect(lines).toHaveLength(2);
  for (const line of lines) expect(line).not.toMatch(/[HV]/);
  const value = page.locator("#nightly-stress-cameras-value");
  await expect(value).toBeHidden();
  await cameras.focus();
  await expect(value).toContainText("Held 4 cameras · broke at 8 cameras");
  await expect(value).toContainText("Broken by: clip latency, schedule lag");
  for (let night = 0; night < 3; night += 1) await cameras.press("ArrowLeft");
  await expect(value).toContainText("No values recorded this night");
  await cameras.press("ArrowLeft");
  await expect(value).toContainText("Held 4 cameras · broke at 8 cameras");
  await expect(value).not.toContainText("Broken by");
  await cameras.press("Home");
  await expect(value).toContainText("Held 2 cameras · broke at 4 cameras");
  await cameras.press("End");
  await expect(value).toContainText("Broken by: clip latency, schedule lag");
  await cameras.press("Escape");
  await expect(value).toBeHidden();
  const box = await cameras.boundingBox();
  await page.mouse.move(box.x + box.width - 1, box.y + box.height / 2);
  await expect(value).toContainText("Held 4 cameras");
  const speed = charts.nth(0);
  await speed.focus();
  await expect(page.locator("#nightly-stress-replay-speed-value")).toContainText("Held 5x · time budget ran out at 10x");
});

// The nightly sample plus two detection detectors over its last five nights and one statistical detector over its
// last two (nightly-detection.json: each night's values by name, {} = nothing recorded), and a non-NFR measurement
// in another group that stays hidden.
const detectionSample = () => {
  const report = nightlySample();
  const detection = JSON.parse(fs.readFileSync(path.join(root, "tests/data/samples_data/nightly/nightly-detection.json"), "utf8"));
  report.metrics.push(...detection.metrics);
  const suites = new Map(detection.metrics.map((metric) => [metric.name, metric.suite]));
  for (const { measuredAt, values } of detection.nights) {
    const night = report.history.find((entry) => entry.measuredAt === measuredAt);
    night.metrics.push(...Object.entries(values).map(([name, value]) => ({ suite: suites.get(name), name, value, met: null })));
  }
  return report;
};

test("49-QA-39 nightly_detection_rows_group_each_detector_and_keep_nfr_rows @issue-1199", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(snapshotUrl("nightly-detection", (report) => { report.nightly = detectionSample(); }));
  // The NFR rows and the summary are as before.
  const nfr = page.locator("#nightly .nightly-rows:not(.stress-rows, .detection-rows, .statistical-rows) .nightly-row");
  await expect(nfr.locator(".nightly-requirement")).toHaveText(["NFR-001", "NFR-002", "NFR-004"]);
  await expect(nfr.locator(".nightly-headline")).toHaveText(["max 0.712 s · target <= 1 s", "max 2.101 s · target <= 2 s", "4 of 4 targets met"]);
  await expect(page.locator(".nightly-summary")).toHaveText("2 of 3 requirements met their target last night");
  await expect(page.locator("#nightly .nightly-group h3")).toHaveText(["Stress (NFR-004)", "Detection quality"]);
  // One row per detector, in the report's order, trend only and without an NFR.
  const rows = page.locator("#nightly .detection-rows .nightly-row");
  await expect(rows.locator(".nightly-name h3")).toHaveText(["long_dwell (rule)", "overcrowding (statistical)"]);
  await expect(rows.locator(".nightly-requirement")).toHaveText(["—", "—"]);
  await expect(rows.locator(".nightly-id .info")).toHaveCount(0);
  await expect(rows.locator(".nightly-status .nightly-trend")).toHaveText(["Trend only", "Trend only"]);
  await expect(rows.locator(".nightly-status .badge")).toHaveCount(0);
  await expect(rows.locator(".nightly-headline")).toHaveText([
    "3 false alarms · 4 misses · recall 0.8333 (Synthetic site, anomaly day)",
    "0 false alarms · 0 misses · recall 1 (Scenarios)",
  ]);
  await expect(rows.nth(0).locator(".nightly-legend span")).toHaveText(["False alarms", "Misses"]);
  // The details reuse the NFR table: every measure, Trend only, and the (i) what/why texts.
  await rows.nth(0).getByRole("button", { name: "Show details" }).click();
  const details = page.locator("#nightly-detection-long-dwell-rule-details");
  await expect(details.locator("tbody tr")).toHaveCount(10);
  await expect(details.locator("td:first-child .nightly-measure > span").nth(6)).toHaveText("long_dwell (rule), Synthetic site, anomaly day: false alarms");
  await expect(details.locator("td:last-child").first()).toHaveText("Trend only");
  await expect(details.locator(".footnote")).toContainText("summed over the sources");
  const why = details.getByRole("button", { name: "What is long_dwell (rule), Scenarios: recall?" });
  await why.click();
  await expect(why).toHaveAttribute("aria-expanded", "true");
  await expect(details.locator(".nightly-explain").filter({ hasText: "Fictional recall for Scenarios." }).locator("strong")).toHaveText(["What it shows", "Why it is measured"]);
  // A measurement in another group stays hidden.
  await expect(page.locator("#nightly")).not.toContainText("Calibration drift");
  for (const width of [320, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
});

test("49-QA-40 nightly_detection_chart_shows_each_night_and_unmeasured_nights @issue-1199", async ({ page }) => {
  await page.goto(snapshotUrl("nightly-detection", (report) => { report.nightly = detectionSample(); }));
  const chart = page.locator("#nightly .detection-rows .nightly-chart").first();
  // From the first recorded night (17 Nov); 19 Nov recorded nothing, so each line breaks there.
  await expect(chart.locator("text", { hasText: "n/m" })).toHaveCount(1);
  await expect(chart.locator("path.nightly-line.false-alarms")).toHaveCount(2);
  await expect(chart.locator("path.nightly-line.misses")).toHaveCount(2);
  const value = page.locator("#nightly-detection-long-dwell-rule-value");
  await expect(value).toBeHidden();
  await chart.focus();
  await expect(value).toContainText("False alarms 3 · Misses 4");
  await expect(value).toContainText("Synthetic site, anomaly day: recall 0.8333 · precision 0.8696");
  await chart.press("ArrowLeft");
  await chart.press("ArrowLeft");
  await expect(value).toContainText("No values recorded this night");
  await chart.press("Home");
  await expect(value).toContainText("Nov 17, 2026");
  await expect(value).toContainText("False alarms 1 · Misses 2");
  await chart.press("End");
  await expect(value).toContainText("False alarms 3 · Misses 4");
  await chart.press("Escape");
  await expect(value).toBeHidden();
  const box = await chart.boundingBox();
  await page.mouse.move(box.x + box.width - 1, box.y + box.height / 2);
  await expect(value).toContainText("False alarms 3 · Misses 4");
});

test("49-QA-41 nightly_statistical_rows_show_checks_abc_and_likely_cause @issue-1199", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto(snapshotUrl("nightly-detection", (report) => { report.nightly = detectionSample(); }));
  await expect(page.locator("#nightly .nightly-subheading")).toHaveText("Statistical detectors: checks A, B and C");
  const row = page.locator("#nightly .statistical-rows .nightly-row");
  await expect(row.locator(".nightly-name h3")).toHaveText(["Long dwell (statistical)"]);
  await expect(row.locator(".nightly-status .nightly-trend")).toHaveText("Trend only");
  await expect(row.locator(".nightly-headline")).toHaveText("Likely cause: none · C 14 false alarms (99 % interval 3–18)");
  await expect(row.locator(".nightly-legend span")).toHaveText(["B: true baseline", "C: learned baseline"]);
  await row.getByRole("button", { name: "Show details" }).click();
  const details = page.locator("#nightly-statistical-long-dwell-statistical-details");
  await expect(details.locator("td:first-child .nightly-measure > span")).toHaveText([
    "Long dwell (statistical), A: learned vs calculated",
    "Long dwell (statistical), B: false alarms, true baseline",
    "Long dwell (statistical), C: false alarms, learned baseline",
    "Long dwell (statistical), recall at size 1.5",
    "Long dwell (statistical), recall at size 2.0",
    "Long dwell (statistical), likely cause",
  ]);
  await expect(details.locator("tbody tr").nth(5).locator("td:nth-child(3)")).toHaveText("none");
  // The chart starts at the detector's first night (20 Nov); only the latest night names the likely cause.
  const chart = row.locator(".nightly-chart");
  await expect(chart.locator("path.nightly-line.check-b")).toHaveCount(1);
  await expect(chart.locator("path.nightly-line.check-c")).toHaveCount(1);
  const value = page.locator("#nightly-statistical-long-dwell-statistical-value");
  await chart.focus();
  await expect(value).toContainText("B: true baseline 11 · C: learned baseline 14");
  await expect(value).toContainText("A: learned vs calculated: 2.4 %");
  await expect(value).toContainText("recall at size 2.0: 0.9");
  await expect(value).toContainText("Likely cause: none");
  await chart.press("Home");
  await expect(value).toContainText("Nov 20, 2026");
  await expect(value).toContainText("B: true baseline 9 · C: learned baseline 12");
  await expect(value).not.toContainText("Likely cause");
});

test("49-QA-42 nightly_sections_without_measurements_show_no_measurements_yet @issue-1199", async ({ page }) => {
  await page.goto(snapshotUrl("nightly-history", (report) => { report.nightly = nightlySample(); }));
  await expect(page.locator("#nightly .nightly-group h3")).toHaveText(["Stress (NFR-004)", "Detection quality"]);
  await expect(page.locator("#nightly .nightly-group .nightly-empty")).toHaveText(["No measurements yet", "No measurements yet"]);
  await expect(page.locator("#nightly .nightly-rows:not(.stress-rows, .detection-rows, .statistical-rows) .nightly-row")).toHaveCount(3);
  await expect(page.locator("#nightly .stress-rows, #nightly .detection-rows, #nightly .statistical-rows")).toHaveCount(0);
  await expect(page.locator("#nightly .nightly-subheading")).toHaveCount(0);
  // With detection measurements, only the Stress section stays empty.
  await page.goto(snapshotUrl("nightly-detection", (report) => { report.nightly = detectionSample(); }));
  await expect(page.locator("#nightly .stress-group .nightly-empty")).toHaveText("No measurements yet");
  await expect(page.locator("#nightly .detection-group .nightly-empty")).toHaveCount(0);
});

test("49-QA-48 nightly_suite_left_out_for_size_shows_its_notice @issue-1307", async ({ page }) => {
  const nightly = JSON.parse(fs.readFileSync(path.join(root, "tests/data/expected_results/nightly/nightly.json"), "utf8"));
  nightly.suites.find((suite) => suite.suite === "latency").state = "too_many";
  await page.goto(snapshotUrl("nightly-too-many", (report) => { report.nightly = nightly; }));
  await expect(page.locator("#nightly .notice")).toHaveText([
    "Suite capacity has no results this night: Missing report",
    "Suite fuzz has no results this night: Invalid report",
    "Suite latency has no results this night: Too many measurements",
  ]);
  await expect(page.locator("#nightly .notice .badge").last()).toHaveText("Too many measurements");
});

test("summary separates pending work and recorded annotations while hostile text stays inert", async ({ page }) => {
  await page.goto(groupedUrl);
  await expect(page.locator("#current-summary")).toContainText("1 expected failure");
  await expect(page.locator("#current-summary")).toContainText("#320 · Reproduce the fictional buffer boundary");
  await page.getByLabel("Search tests or issues").fill("fictional playback gap");
  await expect(page.locator("#result-count")).toContainText("1 of 6 unique reported tests");
  const group = page.locator('[data-issue="320"]');
  await group.locator("summary").click();
  await expect(group).toContainText("config version 1111111");
  await expect(group.locator("img")).toHaveCount(0);
  expect(await page.evaluate(() => window.statusInjected)).toBeUndefined();
});

test("summary exposes runner uncertainty even without failed test records", async ({ page }) => {
  await page.goto(snapshotUrl("collection-error", (report) => {
    report.tests = [];
    report.sources[0].state = "available";
    report.sources[0].collectionErrors = 1;
    report.issueMetadata.annotations = { state: "invalid", reason: "Issue annotations are invalid; impact and next step remain unknown." };
  }));
  await expect(page.locator("#current-summary")).toContainText("0 unexpected outcomes");
  await expect(page.locator("#current-summary")).toContainText("1 report with collection/runner problems");
  await expect(page.locator("#current-summary")).toContainText("Next step unknown");
  await expect(page.locator("#annotation-status")).toContainText("Issue annotations are invalid");
  await expect(page.locator("#test-list")).toContainText("No test results reported yet");
});

test("current staging summary and feature checks reject an earlier deployment version", async ({ page }) => {
  const fixture = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/deploy-status/publication.json"), "utf8"));
  await page.goto(snapshotUrl("changed-deployment", (report) => {
    report.deployment = { commit: fixture.commits["90"], environment: "staging" };
    report.operations.checkedDeployment = { commit: fixture.commits["100"], environment: "staging" };
    report.operations.mergeRequestsCommit = fixture.commits["90"];
    report.operations.mergeRequests = [{ iid: 1, title: fixture.oldMrTitle }];
    report.features.items[0].stagingVerification = { state: "passed", provenance: { commit: fixture.commits["90"] } };
  }));
  await expect(page.locator("#current-summary")).toContainText(fixture.commits["100"].slice(0, 8));
  await expect(page.locator("#current-summary")).not.toContainText(fixture.oldMrTitle);
  await expect(page.locator('[data-feature="metadata-capture"]')).toContainText("Historical staging check: unknown");
  await expect(page.locator(".verification-stat.staging strong")).toHaveText("0/6");
  await page.locator(".deployment-details > summary").click();
  await expect(page.locator("#deployment")).toContainText("Associated merge requests unavailable for this deployment version");
  await expect(page.locator("#deployment")).not.toContainText(fixture.oldMrTitle);
});

test("snapshot age uses singular hour and day labels", async ({ page }) => {
  const fixture = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/deploy-status/publication.json"), "utf8"));
  await page.clock.install({ time: new Date(fixture.times["100"]) });
  await page.goto(snapshotUrl("snapshot-age", (report) => { report.generatedAt = fixture.times["90"]; }));
  await expect(page.locator("#age")).toHaveText("1 hour old");
  await page.clock.fastForward(23 * 60 * 60 * 1000);
  await expect(page.locator("#age")).toHaveText("1 day old · check the latest pipeline");
});

test("older schema-1 JSON remains readable without additive evidence fields", async ({ page }) => {
  const legacy = JSON.parse(fs.readFileSync(path.join(output, "summary.json"), "utf8"));
  for (const key of ["features", "issueMetadata", "history", "system"]) delete legacy[key];
  delete legacy.sprint.evidence;
  delete legacy.operations.health.checks;
  delete legacy.coverage.provenance;
  for (const item of [...legacy.sources, ...legacy.tests, ...legacy.issueChecks]) delete item.provenance;
  const embedded = JSON.stringify(legacy).replaceAll("<", "\\u003c");
  const html = fs.readFileSync(path.join(output, "index.html"), "utf8").replace(
    /(<script id="status-data" type="application\/json">)[\s\S]*?(<\/script>)/,
    (_, start, end) => `${start}${embedded}${end}`,
  );
  const legacyPath = path.join(output, "legacy.html");
  fs.writeFileSync(legacyPath, html);
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto(pathToFileURL(legacyPath).href);
  await expect(page.locator(".metric strong").first()).toHaveText("2");
  await expect(page.locator("#health .unknown")).toHaveCount(4);
  expect(errors).toEqual([]);
});

test("status, component and issue filters work together", async ({ page }) => {
  await page.goto(url);
  await page.getByLabel("Search tests or issues").fill("#280");
  await expect(page.locator("#test-list article")).toHaveCount(1);
  await expect(page.locator("#result-count")).toHaveText("1 of 6 unique reported tests · 1 issue group");
  await page.getByLabel("Component", { exact: true }).selectOption("video");
  await expect(page.locator("#test-list")).toContainText("No tests match");
  await page.getByLabel("Search tests or issues").fill("");
  await page.getByLabel("Result", { exact: true }).selectOption("passed");
  await expect(page.locator("#test-list article")).toHaveCount(2);
});

test("issues expand with keyboard and shared tests keep unique totals with separate orphans", async ({ page }) => {
  await page.goto(groupedUrl);
  await expect(page.locator("#test-list .issue-group")).toHaveCount(4);
  await expect(page.locator("#result-count")).toContainText("3 of 6 unique reported tests");
  await expect(page.locator("#test-list article")).toHaveCount(4);
  const group = page.locator('[data-issue="280"]');
  await expect(group).not.toHaveAttribute("open");
  await group.locator("summary").focus();
  await page.keyboard.press("Enter");
  await expect(group).toHaveAttribute("open", "");
  await expect(group).toContainText("Owner");
  await expect(group).toContainText("@example-owner");
  await expect(group).toContainText("Unknown · review the issue");
  await expect(group).toContainText("Tracker status: closed. Issue state does not establish completion");
  await expect(group.locator("article")).toBeVisible();
  await expect(page.locator(".orphan-group summary")).toHaveText("No issue link · 1 test");
  await expect(page.locator("#test-list img")).toHaveCount(0);
  expect(await page.evaluate(() => window.statusInjected)).toBeUndefined();
});

test("issue titles combine with result and component filters without hiding linked failures", async ({ page }) => {
  await page.goto(groupedUrl);
  await page.getByLabel("Search tests or issues").fill("forbidden zone");
  await expect(page.locator("#result-count")).toContainText("1 of 6 unique reported tests");
  await expect(page.locator("#test-list .issue-group")).toHaveCount(2);
  await expect(page.locator("#test-list article")).toHaveCount(2);
  await page.getByLabel("Result", { exact: true }).selectOption("xfailed");
  await page.getByLabel("Component", { exact: true }).selectOption("video");
  await expect(page.locator("#test-list")).toContainText("No tests match");
  await page.getByLabel("Component", { exact: true }).selectOption("ct2");
  await expect(page.locator("#result-count")).toContainText("1 of 6 unique reported tests");
  await page.getByLabel("Search tests or issues").fill("");
  await page.getByLabel("Result", { exact: true }).selectOption("all");
  await page.getByLabel("Component", { exact: true }).selectOption("all");
  await expect(page.locator("#result-count")).toContainText("6 of 6 unique reported tests");
  await expect(page.locator("#test-list article")).toHaveCount(7);
});

test("mobile overview stays within the viewport and exposes labels", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto(url);
  await expect(
    page.getByRole("heading", { name: "Where we stand." }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.getByLabel("Result", { exact: true }).selectOption("skipped");
  await expect(page.locator("#test-list article")).toHaveCount(1);
});

test("sprint progress distinguishes resolved, new, removed and skipped tests", async ({
  page,
}) => {
  const sprintOutput = path.join(output, "sprint");
  execFileSync(
    process.env.PYTHON || "python3",
    [
      "scripts/deploy_status.py",
      "--reports",
      "tests/data/mocks_data/deploy-status/overview",
      "--output",
      sprintOutput,
      "--sprint-config",
      "tests/data/mocks_data/deploy-status/overview/sprint.json",
    ],
    {
      cwd: root,
      env: fixtureEnv,
    },
  );
  await page.goto(pathToFileURL(path.join(sprintOutput, "index.html")).href);
  await expect(page.locator("#sprint")).toContainText("Fictional sprint");
  await expect(
    page.getByText("Now passing (1)", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("New expected failures (1)", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Removed tests (1)", { exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Skipped / not run (1)", { exact: true }),
  ).toBeVisible();
});

test("coverage keeps measurement scope and health uncertainty visible", async ({ page }) => {
  await page.goto(url);
  await expect(page.locator("#coverage")).toContainText("80%");
  await expect(page.locator("#coverage")).toContainText("50%");
  await expect(page.locator("#coverage")).toContainText("Scope: python-unit-test");
  await expect(page.locator("#health .unknown")).toHaveCount(4);
  await expect(page.locator("#health-evidence")).toContainText("No authenticated health-check evidence");
  await expect(page.locator("#contact")).toContainText("Deployment / infrastructure");
  await expect(page.locator("#bugs")).toContainText("Open bug information unavailable");
  await expect(page.locator("#test-levels")).toContainText("1 expected fail");
});

test("system flow separates metadata normalisation and video with pinned architecture sources", async ({ page }) => {
  await page.goto(url);
  await expect(page.locator("#system")).toContainText("Normalise into validated track_completed records or explicit rejections");
  await expect(page.locator("#system")).toContainText("Only the loader inserts event snapshots");
  await expect(page.locator("#system")).toContainText("manually started");
  await expect(page.locator("#system .video-flow")).toContainText("Camera RTSP");
  await expect(page.locator("#system .video-flow")).toContainText("pixels are never analysed");
  await expect(page.locator("#system")).toContainText("Staging does not run camera capture or the video buffer");
  await expect(page.locator("#system")).toContainText("Architecture documentation owners: @prias732, @johlo529");
  await page.setViewportSize({ width: 390, height: 844 });
  const demo = page.locator('[data-feature="statistical-detection"]');
  await demo.locator("summary").click();
  await expect(demo).toContainText("Synthetic local replay (#200), not staging verification");
  await expect(demo).toContainText("1d9e3733158d802e36268efc47f308133d1c0f77");
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});

test("feature declarations and selected checks do not imply staging verification", async ({ page }) => {
  const featureOutput = path.join(output, "feature-register");
  execFileSync(process.env.PYTHON || "python3", [
    "scripts/deploy_status.py", "--reports", "tests/data/mocks_data/deploy-status/overview", "--output", featureOutput,
    "--feature-config", "tests/data/mocks_data/deploy-status/features.json",
  ], { cwd: root, env: fixtureEnv });
  await page.goto(pathToFileURL(path.join(featureOutput, "index.html")).href);
  const feature = page.locator('[data-feature="fictional-video"]');
  await expect(feature).toContainText("Documented: built");
  await expect(feature).toContainText("Selected checks: passed");
  await expect(feature).toContainText("Historical staging check: unknown");
  await expect(feature).toContainText("Owner: Unknown");
  await feature.locator("summary").focus();
  await page.keyboard.press("Space");
  await expect(feature.locator("details")).toHaveAttribute("open", "");
  await expect(feature).toContainText("Demo path: Unknown");
  await expect(feature.locator("article")).toHaveCount(1);
});

test("dated history shows report deltas without requiring a sprint", async ({ page }) => {
  const fixture = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/deploy-status/history.json"), "utf8"));
  const report = JSON.parse(fs.readFileSync(path.join(output, "summary.json"), "utf8"));
  const historyDirectory = path.join(output, "dated-history");
  const snapshotPath = path.join(output, "dated-summary.json");
  report.generatedAt = fixture.firstAt;
  report.pipeline.id = "fictional-history-1";
  report.pipeline.commit = fixture.firstCommit;
  fs.writeFileSync(snapshotPath, JSON.stringify(report));
  const capture = () => execFileSync(process.env.PYTHON || "python3", ["scripts/deploy_status.py", "--capture-history", snapshotPath, "--history-dir", historyDirectory], { cwd: root, env: fixtureEnv });
  capture();
  report.generatedAt = fixture.secondAt;
  report.pipeline.id = "fictional-history-2";
  report.pipeline.commit = fixture.secondCommit;
  report.tests[0].status = "failed";
  report.tests[2].status = "passed";
  report.tests.splice(1, 1);
  report.deployment = { commit: fixture.secondCommit, jobId: 11, environment: "staging", finishedAt: fixture.secondAt };
  fs.writeFileSync(snapshotPath, JSON.stringify(report));
  capture();
  const historyOutput = path.join(output, "history-site");
  execFileSync(process.env.PYTHON || "python3", ["scripts/deploy_status.py", "--reports", "tests/data/mocks_data/deploy-status/overview", "--output", historyOutput, "--history-dir", historyDirectory], { cwd: root, env: fixtureEnv });
  await page.goto(pathToFileURL(path.join(historyOutput, "index.html")).href);
  await expect(page.locator("#sprint")).toContainText("No sprint baseline configured");
  await page.locator(".history-details > summary").click();
  const latest = page.locator("#history > details").first();
  await latest.locator(":scope > summary").click();
  await expect(latest).toContainText("No active sprint scope");
  await expect(latest).toContainText("New regressions (1)");
  await expect(latest).toContainText("Expected failures now passing (1)");
  await expect(latest).toContainText("Removed checks (1)");
  await expect(latest).toContainText("Newly observed successful deployment record");
  await expect(latest).toContainText("does not verify new product functionality");
});

test("documentation-only snapshot labels omitted application checks", async ({ page }) => {
  const docsOutput = path.join(output, "docs-only");
  execFileSync(
    process.env.PYTHON || "python3",
    [
      "scripts/deploy_status.py",
      "--reports", path.join(output, "empty-reports"),
      "--output", docsOutput,
    ],
    {
      cwd: root,
      env: {
        ...fixtureEnv,
        APPLICATION_CHECKS: "not_required",
        CI_PIPELINE_ID: "",
        CI_COMMIT_SHA: "",
        CI_PIPELINE_SOURCE: "push",
        CI_COMMIT_BRANCH: "main",
        CI_DEFAULT_BRANCH: "main",
      },
    },
  );
  await page.goto(pathToFileURL(path.join(docsOutput, "index.html")).href);
  await expect(page.locator("#completeness")).toContainText("Documentation-only changes");
  await expect(page.locator("#sources .badge.missing")).toHaveCount(0);
  await expect(page.locator("#sources .badge.not_required")).not.toHaveCount(0);
  await expect(page.locator("#sources")).toContainText("not required for this change set");
  await expect(page.locator("#test-levels")).toContainText("Not required for this pipeline");
  await expect(page.locator("#notices")).not.toContainText("Some test reports are unavailable");
  await expect(page.locator(".metric strong")).toHaveText(["—", "—", "—", "—", "—", "—", "—"]);
});

test("offline runtime evidence expires while open and endpoint failures remain visible without a version", async ({ page }) => {
  const fixture = JSON.parse(fs.readFileSync(path.join(root, "tests/data/mocks_data/deploy-status/operations.json"), "utf8"));
  const report = JSON.parse(fs.readFileSync(path.join(output, "summary.json"), "utf8"));
  report.operations.health = {
    checkedAt: fixture.probe.checkedAt, expiresAt: fixture.now, versionVerified: false,
    checks: Object.fromEntries(["api", "database", "access", "flow"].map((key) => [key, {
      state: key === "api" ? "failed" : "unknown", lastResult: key === "api" ? "failed" : "passed", scope: "endpoint_only",
      provenance: { observedAt: fixture.probe.checkedAt, source: "jobs/200/artifacts/reports/status/health.json" },
    }])),
  };
  report.operations.checkedDeployment = fixture.deployment;
  const embedded = JSON.stringify(report).replaceAll("<", "\\u003c");
  const html = fs.readFileSync(path.join(output, "index.html"), "utf8").replace(
    /(<script id="status-data" type="application\/json">)[\s\S]*?(<\/script>)/,
    (_, start, end) => `${start}${embedded}${end}`,
  );
  const healthPath = path.join(output, "health.html");
  fs.writeFileSync(healthPath, html);
  await page.clock.install({ time: new Date(fixture.probe.checkedAt) });
  const external = [];
  page.on("request", (request) => { if (/^https?:/.test(request.url())) external.push(request.url()); });
  await page.goto(pathToFileURL(healthPath).href);
  await expect(page.locator('[data-check="api"] .failed')).toHaveText("Failed");
  await expect(page.locator('[data-check="api"]')).toContainText("Endpoint observed: failed · runtime version unverified");
  await expect(page.locator('[data-check="flow"]')).toContainText("Endpoint observed: passed · runtime version unverified");
  await page.clock.runFor(6 * 60 * 1000);
  await expect(page.locator("#health .stale")).toHaveCount(4);
  await expect(page.locator("#health-evidence")).toContainText("Evidence expired");
  await expect(page.locator('[data-check="api"]')).toContainText("Endpoint observed: failed");
  expect(external).toEqual([]);
  await page.reload();
  await expect(page.locator("#health .stale")).toHaveCount(4);
});


test("progress forecast shows published values and source rows without recalculating", async ({ page }) => {
  const progress = progressScenarios.normal;
  const target = snapshotUrl("progress", (report) => {
    report.progress = structuredClone(progress);
    report.progress.groups.recent[0].reportedId = "41-99";
  });
  await page.goto(target);
  await page.getByRole("link", { name: "Progress & forecast", exact: true }).click();
  await page.locator(".test-calculation > summary").click();
  await expect(page.locator(".test-calculation .forecast-value")).toHaveText(["1", "1", "1", "1"]);
  await expect(page.locator("#progress")).toContainText("Of 2 pending W-T IDs");
  await expect(page.locator("#progress")).toContainText("0 vs previous 7 days (1)");
  await expect(page.getByRole("img", { name: "Historical completions and forecast to 10 Dec 2026" })).toBeVisible();
  await expect(page.locator("#progress")).toContainText("Latest seven days:");
  await expect(page.locator("#progress")).toContainText("Previous seven days:");
  await expect(page.locator("#progress")).toContainText("Left endpoint excluded; right endpoint included");
  await expect(page.locator("#progress-chart-description")).toContainText("deduplicate each window separately");
  await expect(page.locator(".test-calculation .forecast-projection")).toHaveCount(1);
  const recent = page.locator(".forecast-trace details").nth(0);
  await recent.locator("summary").focus();
  await page.keyboard.press("Enter");
  await expect(recent.locator("li")).toHaveCount(1);
  await expect(recent).toContainText("41-1");
  await expect(recent).toContainText("originally reported as 41-99");
  await expect(recent).toContainText("xfailed → xpassed");
  await expect(recent.getByRole("link", { name: "Report row ↗" })).toHaveAttribute("href", /complete.*#L/);
  await expect(recent).toContainText("CI evidence unavailable");
  for (const width of [390, 768]) {
    await page.setViewportSize({ width, height: 900 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  }
});

test("progress forecast explains why conflicting report rows pause it", async ({ page }) => {
  const target = snapshotUrl("progress-conflict", (report) => {
    report.progress = {
      state: "unavailable",
      reasonCode: "conflicting_test_id",
      reason: "The test report history gives the same ID to conflicting rows. The forecast is paused until the conflict is resolved.",
    };
  });
  await page.goto(target);
  await expect(page.locator("#progress")).toContainText("The forecast is paused");
  await expect(page.locator("#progress .forecast-value")).toHaveCount(0);
});

test("requirements lead with scoped cards, history and traceable direct evidence", async ({ page, browser }) => {
  const progress = progressScenarios.normal;
  await page.goto(snapshotUrl("requirements", (report) => { report.progress = progress; }));
  await expect(page.locator(".requirement-cards .forecast-value")).toHaveText(["1", "1", "2", "3"]);
  await expect(page.locator(".requirement-capacity .forecast-value")).toHaveText("0");
  await expect(page.locator("#progress")).toContainText("Formal acceptance remains unverified");
  await expect(page.locator("#progress")).toContainText("0 further IDs appear in report links");
  await expect(page.locator(".test-calculation")).not.toHaveAttribute("open", "");
  const chart = page.getByRole("img", { name: "Requirements forecast to 10 Dec 2026" });
  await expect(chart).toBeVisible();
  await expect(page.locator(".requirement-chart .forecast-projection")).toHaveCount(1);
  await chart.focus();
  await page.keyboard.press("End");
  await expect(page.locator("#requirement-chart-value")).toContainText("Known-test scenario: 2 test-complete requirements");
  await expect(page.locator("#requirement-chart-value")).toContainText("Unlimited scope: 1 total (+0 additional)");
  await page.keyboard.press("Home");
  await expect(page.locator("#requirement-chart-value")).toContainText("Report-backed:");
  await expect(page.locator("#requirement-chart-value")).not.toContainText("Unlimited scope");
  await page.keyboard.press("Escape");
  await expect(page.locator("#requirement-chart-value")).toBeHidden();
  await page.locator(".requirement-trace > summary").click();
  const removed = page.locator(".requirement-trace > details").filter({ has: page.locator("summary", { hasText: "FR-004" }) });
  await removed.locator("summary").click();
  await expect(removed).toContainText("41-4");
  await expect(removed).toContainText("Removed from current report");
  await expect(removed.getByRole("link", { name: "Pinned notebook description ↗" })).toHaveAttribute("href", /fictional-main|recomplete/);
  const touch = await browser.newContext({ hasTouch: true, viewport: { width: 390, height: 844 } });
  const touchPage = await touch.newPage();
  await touchPage.goto(snapshotUrl("requirements-touch", (report) => { report.progress = progress; }));
  const touchChart = touchPage.locator(".requirement-chart svg");
  await touchChart.scrollIntoViewIfNeeded();
  const point = await touchChart.evaluate((svg) => {
    const p = svg.createSVGPoint(); p.x = 604; p.y = 120;
    const screen = p.matrixTransform(svg.getScreenCTM());
    return { x: screen.x, y: screen.y };
  });
  await touchPage.touchscreen.tap(point.x, point.y);
  await expect(touchPage.locator("#requirement-chart-value")).toBeVisible();
  expect(await touchPage.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await touch.close();
});

test("requirement chart distinguishes unavailable futures from a flat zero scenario", async ({ page }) => {
  for (const [name, expected] of [
    ["insufficient", "Scenario unavailable: insufficient catalog history"],
    ["zeroRate", "no additional named completions"],
  ]) {
    await page.goto(snapshotUrl(`requirements-${name}`, (report) => { report.progress = progressScenarios[name]; }));
    await expect(page.locator(".requirement-capacity .forecast-value")).toHaveText("—");
    const chart = page.locator(".requirement-chart svg");
    await chart.focus();
    await page.keyboard.press("End");
    await expect(page.locator("#requirement-chart-value")).toContainText("End of 10 Dec 2026");
    await expect(page.locator("#requirement-chart-value")).toContainText(expected);
    await chart.scrollIntoViewIfNeeded();
    const point = await chart.evaluate((svg) => {
      const p = svg.createSVGPoint(); p.x = 604; p.y = 120;
      const screen = p.matrixTransform(svg.getScreenCTM());
      return { x: screen.x, y: screen.y };
    });
    await page.mouse.move(point.x, point.y);
    await expect(page.locator("#requirement-chart-value")).toContainText(expected);
    await expect(page.locator(".requirement-chart .forecast-projection")).toHaveCount(name === "zeroRate" ? 1 : 0);
    await expect(page.locator(".requirement-chart .forecast-capacity")).toHaveCount(0);
  }
});

test("reassigned and support-only tests stay incomplete in requirement history and trace", async ({ page }) => {
  for (const [name, expected] of [["reassigned", "Direct link removed"], ["supportOnly", "Now supporting only"]]) {
    const progress = progressScenarios[name];
    expect(progress.requirements.chart.historical.map((point) => point.completed)).toEqual([2, 1, 1]);
    await page.goto(snapshotUrl(`requirements-${name}`, (report) => { report.progress = progress; }));
    await page.locator(".requirement-trace > summary").click();
    const row = page.locator(".requirement-trace > details").filter({ has: page.locator("summary", { hasText: "FR-002" }) });
    await row.locator("summary").click();
    await expect(row).toContainText(expected);
    await expect(row).toContainText("xpassed · not directly linked");
    await expect(row).toContainText("Incomplete");
  }
});

test("coherent forecast edge cases and clock shifts preserve the published snapshot", async ({ browser }) => {
  test.setTimeout(60000);
  for (const name of ["insufficient", "zeroRate", "beforeDeadline", "atDeadline", "pastDeadline", "zeroScope"]) {
    const progress = progressScenarios[name];
    const target = snapshotUrl(`progress-${name}`, (report) => { report.progress = progress; });
    const context = await browser.newContext({ timezoneId: "Europe/Stockholm" });
    const page = await context.newPage();
    const external = [];
    const errors = [];
    page.on("request", (request) => { if (/^https?:/.test(request.url())) external.push(request.url()); });
    page.on("pageerror", (error) => errors.push(error.message));
    await page.clock.install({ time: new Date(progress.asOf) });
    await page.goto(target);
    await page.locator(".test-calculation > summary").click();
    const values = await page.locator(".test-calculation .forecast-value").allTextContents();
    const windows = await page.locator(".test-calculation > .footnote").first().textContent();
    const paths = await page.locator(".test-calculation .progress-chart path").evaluateAll((items) => items.map((item) => item.getAttribute("d")));
    expect(values).toEqual([progress.weeklyRate, progress.projectedCompletions, progress.remainingAtDeadline, progress.capacityCompletions].map((value) => value === null ? "—" : String(value)));
    if (name === "insufficient") await expect(page.locator("#progress")).toContainText("otillräckligt underlag");
    if (name === "zeroRate") await expect(page.locator("#progress")).toContainText("no estimated finish date");
    if (name === "beforeDeadline") expect(progress.deadlinePassed).toBe(false);
    if (name === "atDeadline" || name === "pastDeadline") {
      expect(progress.deadlinePassed).toBe(true);
      await expect(page.locator(".test-calculation .forecast-projection")).toHaveCount(0);
      await expect(page.locator(".requirement-chart .forecast-capacity")).toHaveCount(0);
      expect(progress.projectedCompletions).toBe(0);
    }
    if (name === "zeroScope") {
      expect(progress.remaining).toBe(0);
      await expect(page.locator(".requirement-cards .forecast-value").nth(1)).toHaveText("0");
      await expect(page.locator(".requirement-capacity .forecast-value")).toHaveText("1");
      await expect(page.locator(".requirement-chart .forecast-capacity")).toHaveCount(1);
      await page.locator(".requirement-chart svg").press("End");
      await expect(page.locator("#requirement-chart-value")).toContainText("Known-test scenario: 3 test-complete requirements");
      await expect(page.locator("#requirement-chart-value")).toContainText("Unlimited scope: 4 total (+1 additional)");
      await expect(page.locator(".test-calculation .forecast-projection")).toHaveCount(0);
      await expect(page.locator("#progress")).toContainText("No pending W-T IDs");
      expect(progress.estimatedFinish).toBeNull();
    }
    await page.clock.fastForward(365 * 24 * 60 * 60 * 1000);
    expect(await page.locator(".test-calculation .forecast-value").allTextContents()).toEqual(values);
    expect(await page.locator(".test-calculation > .footnote").first().textContent()).toBe(windows);
    expect(await page.locator(".test-calculation .progress-chart path").evaluateAll((items) => items.map((item) => item.getAttribute("d")))).toEqual(paths);
    expect(external).toEqual([]);
    expect(errors).toEqual([]);
    await context.close();
  }
});

test("forecast dates stay in Stockholm across browser time zones and keyboard sizes", async ({ browser }) => {
  test.setTimeout(60000);
  const target = snapshotUrl("progress-zones", (report) => { report.progress = progressScenarios.normal; });
  const results = [];
  for (const timezoneId of ["Europe/Stockholm", "America/Los_Angeles"]) {
    const context = await browser.newContext({ timezoneId, viewport: { width: 390, height: 844 } });
    const page = await context.newPage();
    const errors = [];
    const external = [];
    page.on("pageerror", (error) => errors.push(error.message));
    page.on("request", (request) => { if (/^https?:/.test(request.url())) external.push(request.url()); });
    await page.goto(target);
    await page.locator(".test-calculation > summary").click();
    await page.locator(".forecast-trace details").first().locator("summary").focus();
    await page.keyboard.press("Enter");
    await expect(page.locator(".forecast-trace details").first()).toHaveAttribute("open", "");
    results.push(await page.locator("#progress").innerText());
    for (const width of [390, 768]) {
      await page.setViewportSize({ width, height: 844 });
      expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    }
    await expect(page.locator("#progress")).toContainText("Europe/Stockholm");
    await expect(page.locator("#progress")).toContainText("CET");
    expect(external).toEqual([]);
    expect(errors).toEqual([]);
    await context.close();
  }
  expect(results[0]).toBe(results[1]);
});

test("legacy data shows no inferred forecast", async ({ page }) => {
  await page.goto(snapshotUrl("legacy-progress", (report) => { delete report.progress; }));
  await expect(page.locator("#progress")).toContainText("No forecast was inferred");
});


test("uncapped capacity is separate from pending scope and charts expose pointer and keyboard values", async ({ page, browser }) => {
  const progress = progressScenarios.uncapped;
  const errors = [], external = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("request", (request) => { if (/^https?:/.test(request.url())) external.push(request.url()); });
  await page.goto(snapshotUrl("capacity", (report) => { report.progress = progress; }));
  await page.locator(".test-calculation > summary").click();
  await expect(page.locator(".test-calculation .forecast-value")).toHaveText(["2", "1", "0", "3"]);
  const capacity = page.getByRole("img", { name: "Uncapped capacity forecast to 10 Dec 2026" });
  await expect(capacity).toBeVisible();
  await expect(page.locator(".capacity-chart")).toContainText("enough comparable work");
  await capacity.focus();
  await page.keyboard.press("End");
  await expect(page.locator("#capacity-chart-value")).toContainText("Capacity: 3 additional W-T IDs");
  await expect(page.locator("#capacity-chart-value")).toContainText("End of 10 Dec 2026");
  await expect(page.locator(".capacity-chart .forecast-cursor")).toHaveAttribute("x1", "604");
  await page.keyboard.press("Home");
  await expect(page.locator("#capacity-chart-value")).toContainText("Capacity: 0 additional W-T IDs");
  await page.keyboard.press("ArrowRight");
  await expect(page.locator("#capacity-chart-value")).toContainText("29 Nov 2026");
  await page.keyboard.press("Escape");
  await expect(page.locator("#capacity-chart-value")).toBeHidden();
  // Move to the actual SVG plot coordinates, including letterboxing at each width.
  for (const width of [1440, 768, 390]) {
    await page.setViewportSize({ width, height: 1000 });
    await capacity.scrollIntoViewIfNeeded();
    const point = await capacity.evaluate((svg) => {
      const p = svg.createSVGPoint(); p.x = 604; p.y = 120;
      const mapped = p.matrixTransform(svg.getScreenCTM());
      return { x: mapped.x, y: mapped.y };
    });
    await page.mouse.move(point.x, point.y);
    await expect(page.locator("#capacity-chart-value")).toContainText("Capacity: 3 additional W-T IDs");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
    const tooltip = await page.locator("#capacity-chart-value").boundingBox();
    expect(tooltip.width).toBeGreaterThanOrEqual(220);
    expect(tooltip.x).toBeGreaterThanOrEqual(0);
    expect(tooltip.x + tooltip.width).toBeLessThanOrEqual(width + 1);
    const middle = await capacity.evaluate((svg) => {
      const p = svg.createSVGPoint(); p.x = 325; p.y = 120;
      const mapped = p.matrixTransform(svg.getScreenCTM());
      return { x: mapped.x, y: mapped.y };
    });
    await page.mouse.move(middle.x, middle.y);
    await expect(page.locator("#capacity-chart-value")).toContainText("Capacity: 1 additional W-T IDs");
  }
  const scope = page.getByRole("img", { name: "Historical completions and forecast to 10 Dec 2026" });
  await scope.focus();
  await page.keyboard.press("Home");
  await expect(page.locator("#progress-chart-value")).toContainText("Historical: 0 completed W-T IDs");
  await page.keyboard.press("End");
  await expect(page.locator("#progress-chart-value")).toContainText("Forecast: 3 cumulative W-T IDs (+1 additional)");
  await page.keyboard.press("Escape");
  await expect(page.locator("#progress-chart-value")).toBeHidden();
  expect(errors).toEqual([]);
  expect(external).toEqual([]);
  const touchContext = await browser.newContext({ hasTouch: true, viewport: { width: 390, height: 844 } });
  const touchPage = await touchContext.newPage();
  await touchPage.goto(snapshotUrl("capacity-touch", (report) => { report.progress = progress; }));
  await touchPage.locator(".test-calculation > summary").click();
  const touchChart = touchPage.locator(".capacity-chart svg");
  await touchChart.scrollIntoViewIfNeeded();
  const touchPoint = await touchChart.evaluate((svg) => {
    const p = svg.createSVGPoint(); p.x = 604; p.y = 120;
    const mapped = p.matrixTransform(svg.getScreenCTM());
    return { x: mapped.x, y: mapped.y };
  });
  await touchPage.touchscreen.tap(touchPoint.x, touchPoint.y);
  await expect(touchPage.locator("#capacity-chart-value")).toBeVisible();
  await expect(touchPage.locator("#capacity-chart-value")).toContainText("Capacity: 3 additional W-T IDs");
  await touchContext.close();
});

test("older progress data keeps capacity unknown without inferring it in the browser", async ({ page }) => {
  const progress = structuredClone(progressScenarios.normal);
  delete progress.capacityCompletions;
  delete progress.chart.capacity;
  await page.goto(snapshotUrl("legacy-capacity", (report) => { report.progress = progress; }));
  await page.locator(".test-calculation > summary").click();
  await expect(page.locator(".test-calculation .forecast-value")).toHaveText(["1", "1", "1", "—"]);
  await expect(page.locator(".capacity-chart")).toHaveCount(0);
});
