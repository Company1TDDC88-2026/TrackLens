/* A static snapshot: no credentials, external libraries or browser API calls. */
"use strict";
const data = JSON.parse(document.getElementById("status-data").textContent);
const labels = {
  passed: "Passed",
  xfailed: "Expected fail",
  failed: "Failed",
  xpassed: "Unexpected pass",
  error: "Error",
  skipped: "Skipped",
  not_run: "Not run",
  missing: "Missing report",
  not_required: "Not required",
  invalid: "Invalid report",
  too_many: "Too many measurements",
  available: "Available",
  success: "Success",
  running: "Running",
  pending: "Pending",
  canceled: "Canceled",
  manual: "Manual",
  created: "Created",
};
const byId = (id) => document.getElementById(id);
const el = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
};
const badge = (status) =>
  el(
    "span",
    labels[status] || status || "Unknown",
    `badge ${status || "unknown"}`,
  );
function link(text, url) {
  const node = el("a", text);
  if (url) {
    try {
      const parsed = new URL(url);
      if (["https:", "http:"].includes(parsed.protocol)) {
        node.href = parsed.href;
        node.rel = "noopener noreferrer";
      }
    } catch {
      /* Unavailable metadata remains plain text. */
    }
  }
  return node;
}
const resultStatuses = ["passed", "xfailed", "failed", "xpassed", "error", "skipped", "not_run"];
function resultBar(tests, missing = 0) {
  const bar = el("div", undefined, "result-bar");
  bar.setAttribute("aria-hidden", "true");
  const total = tests.length + missing;
  for (const status of [...resultStatuses, "missing"]) {
    const count = status === "missing" ? missing : tests.filter((test) => test.status === status).length;
    if (!count) continue;
    const segment = el("span", undefined, `segment ${status}`);
    segment.style.flexGrow = count;
    bar.append(segment);
  }
  if (!total) bar.classList.add("no-evidence");
  return bar;
}
const date = (value) =>
  value
    ? new Date(value).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "Unavailable";
byId("updated").textContent = date(data.generatedAt);
byId("updated").dateTime = data.generatedAt;
function updateAge() {
  const hours = Math.max(
    0,
    Math.floor((Date.now() - new Date(data.generatedAt)) / 3600000),
  );
  byId("age").textContent =
    hours >= 24
      ? `${Math.floor(hours / 24)} ${Math.floor(hours / 24) === 1 ? "day" : "days"} old · check the latest pipeline`
      : hours
        ? `${hours} ${hours === 1 ? "hour" : "hours"} old`
        : "Captured within the last hour";
}
updateAge();
setInterval(updateAge, 60000);
byId("branch").textContent = data.pipeline.branch;
byId("commit").textContent =
  data.pipeline.commit?.slice(0, 8) || "Local preview";
byId("pipeline-link").replaceWith(
  link(
    `Pipeline ${data.pipeline.id ? `#${data.pipeline.id}` : "details"} ↗`,
    data.pipeline.url,
  ),
);
byId("completeness").textContent = data.pipeline.applicationChecks === "not_required"
  ? "Documentation-only changes · application checks not required"
  : (data.pipeline.reportsComplete ?? data.pipeline.complete)
    ? "All required test reports available"
    : "Partial results · see report availability";
const runnerProblems = data.sources.filter(
  (source) =>
    source.collectionErrors ||
    (source.exitCode && ![1, 5].includes(source.exitCode)),
);
if (runnerProblems.length)
  byId("notices").append(
    el(
      "p",
      "Some test runners reported collection or execution errors. Review report availability and the CI jobs before interpreting the counts.",
      "notice",
    ),
  );
for (const message of data.notices)
  byId("notices").append(el("p", message, "notice"));
if (data.sources.some((source) => source.included && ["missing", "invalid"].includes(source.state)))
  byId("notices").append(
    el(
      "p",
      "Some test reports are unavailable. Counts cover observed results only; unreported tests have no inferred result.",
      "notice",
    ),
  );
for (const status of [
  "passed",
  "xfailed",
  "failed",
  "xpassed",
  "error",
  "skipped",
  "not_run",
]) {
  const metric = el("div", undefined, `metric ${status}`);
  metric.append(
    el("strong", data.counts ? data.counts[status].toLocaleString() : "—"),
    el("span", labels[status]),
  );
  byId("metrics").append(metric);
}
const deployed = Object.hasOwn(data.operations || {}, "checkedDeployment") ? data.operations.checkedDeployment : data.deployment;
const deploymentMrBound = deployed && (Object.hasOwn(data.operations || {}, "mergeRequestsCommit") ? data.operations.mergeRequestsCommit === deployed.commit : !Object.hasOwn(data.operations || {}, "checkedDeployment"));
const deployedMergeRequests = deploymentMrBound ? data.operations?.mergeRequests || [] : [];
const summaryCards = [
  ["Latest recorded delivery", deployed ? `${deployed.commit.slice(0, 8)} · ${date(deployed.finishedAt)}` : "Current staging deployment unknown", deployedMergeRequests.length ? deployedMergeRequests.map((mr) => `!${mr.iid} ${mr.title}`).join(" · ") : "No version-bound delivery description available. Deployment metadata does not verify functionality."],
];
const unexpected = data.tests.filter((test) => ["failed", "error", "xpassed"].includes(test.status));
const expected = data.tests.filter((test) => test.status === "xfailed");
const missingReports = data.sources.filter((source) => source.included && ["missing", "invalid"].includes(source.state));
const unreliableReports = data.sources.filter((source) => source.included && source.state === "available" && (source.collectionErrors || ![0, 1].includes(source.exitCode ?? 0)));
summaryCards.push(["Blockers / pending work", data.counts ? `${unexpected.length} unexpected outcomes (fail/error/XPASS) · ${expected.length} expected ${expected.length === 1 ? "failure" : "failures"}` : "Test outcomes unavailable", `${missingReports.length} required report ${missingReports.length === 1 ? "source" : "sources"} unavailable · ${unreliableReports.length} ${unreliableReports.length === 1 ? "report" : "reports"} with collection/runner problems. Expected failures are pending or deferred work; release impact needs an explicit issue annotation.`]);
const attentionIssues = new Set([...unexpected, ...expected].flatMap((test) => test.issues || []));
const nextIssue = (data.issueMetadata?.items || []).find((issue) => attentionIssues.has(issue.iid) && issue.nextStep && issue.annotation?.state === "available");
summaryCards.push(["Registered next step", nextIssue ? `#${nextIssue.iid} · ${nextIssue.nextStep}` : "Next step unknown", nextIssue ? `Owner: ${nextIssue.owner || "Unknown"}. Source version ${nextIssue.annotation.provenance.commit?.slice(0, 8) || "Unknown"}.` : "No reviewed next-step annotation is recorded for the reported pending work. Expand its issue evidence below."]);
for (const [title, value, detail] of summaryCards) {
  const card = el("article");
  card.append(el("h3", title), el("p", value, "summary-value"), el("p", detail, "footnote"));
  byId("current-summary").append(card);
}
if (deployed) {
  byId("deployment").append(
    link(deployed.commit.slice(0, 8), data.pipeline.projectUrl ? `${data.pipeline.projectUrl}/-/commit/${encodeURIComponent(deployed.commit)}` : null),
    el("p", `${deployed.environment || "staging"} / ${deployed.branch || "Branch unavailable"}`, "deploy-detail"),
    el("p", `Deployed ${date(deployed.finishedAt)}`, "deploy-detail"),
    el("p", deployed.imageRef || "Image digest unavailable", "deploy-detail"),
  );
  const links = el("div", undefined, "deploy-links");
  links.append(
    link("Open staging ↗", deployed.url),
    link("Deployment job ↗", deployed.jobUrl),
  );
  for (const mr of deployedMergeRequests) links.append(link(`!${mr.iid} · ${mr.title}`, mr.url));
  byId("deployment").append(links);
  if (!deploymentMrBound || data.operations?.mergeRequestsState === "unknown") byId("deployment").append(el("p", "Associated merge requests unavailable for this deployment version.", "footnote"));
} else
  byId("deployment").append(
    el("p", `Current deployment information unavailable.${data.deployment?.commit ? ` The test snapshot recorded ${data.deployment.commit.slice(0, 8)}; current staging version is unknown.` : ""}`, "empty"),
  );
for (const job of [...data.pipeline.jobs].reverse()) {
  const row = el("div", undefined, "job");
  row.append(link(job.name, job.web_url), badge(job.status));
  byId("jobs").append(row);
}
if (!data.pipeline.jobs.length)
  byId("jobs").append(
    el(
      "p",
      "Job status unavailable. Open the pipeline for live progress.",
      "empty",
    ),
  );
for (const level of data.disabledLevels) {
  const row = el("div", undefined, "job");
  row.append(
    el("span", `Level ${level}`),
    el("span", "Not activated", "badge"),
  );
  byId("jobs").append(row);
}
for (const source of data.sources) {
  const row = el("tr");
  const name = el("td", source.job + (!source.included ? " · rerun" : ""));
  name.title = source.file;
  name.append(el("div", source.file, "test-meta"));
  const report = el("td");
  report.append(badge(source.state));
  if (source.reason) report.append(el("p", source.reason));
  if (source.collectionErrors)
    report.append(
      el("p", `${source.collectionErrors} collection / runner errors`),
    );
  if (source.exitCode)
    report.append(el("p", `Runner exit code ${source.exitCode}`));
  const job = el("td");
  job.append(badge(source.jobStatus));
  const total = source.counts
    ? Object.values(source.counts).reduce((a, b) => a + b, 0)
    : "—";
  row.append(
    name,
    el("td", source.level),
    report,
    job,
    el("td", String(total)),
  );
  byId("sources").append(row);
}
for (const component of [
  ...new Set(data.tests.map((test) => test.component)),
].sort()) {
  const option = el("option", component);
  option.value = component;
  byId("component-filter").append(option);
}
function testRow(test) {
  const row = el("article", undefined, "test-row");
  const info = el("div");
  info.append(el("div", test.id, "test-name"));
  if (test.reason) info.append(el("p", test.reason, "test-reason"));
  info.append(
    el(
      "p",
      `Level ${test.level} / ${test.component} / ${test.job}${test.flaky ? " / flaky: passed after retry" : ""}`,
      "test-meta",
    ),
  );
  const issues = el("div", undefined, "issue-links");
  for (const issue of test.issues || [])
    issues.append(
      link(
        `#${issue}`,
        data.pipeline.projectUrl
          ? `${data.pipeline.projectUrl}/-/issues/${encodeURIComponent(issue)}`
          : null,
      ),
    );
  if (!issues.childNodes.length) issues.append(el("span", "No issue link"));
  row.append(badge(test.status), info, issues);
  return row;
}
const issueMetadata = new Map((data.issueMetadata?.items || []).map((issue) => [String(issue.iid), issue]));
if (data.issueMetadata?.annotations?.state === "invalid") byId("annotation-status").append(el("p", data.issueMetadata.annotations.reason, "notice"));
function issueGroup(iid, tests) {
  const issue = issueMetadata.get(iid) || {};
  const group = el("details", undefined, "issue-group");
  group.dataset.issue = iid;
  const summary = el("summary");
  summary.append(el("strong", `#${iid} · ${issue.title || "Title unavailable"}`));
  const outcomes = [...new Set(tests.map((test) => test.status))].map((status) => `${tests.filter((test) => test.status === status).length} ${labels[status].toLowerCase()}`);
  summary.append(el("span", outcomes.join(" · "), "group-outcomes"));
  group.append(summary);
  const context = el("dl", undefined, "issue-context");
  for (const [title, value] of [["Impact", issue.impact], ["Owner", issue.owner], ["Next step", issue.nextStep]]) {
    context.append(el("dt", title), el("dd", value || "Unknown · review the issue"));
  }
  group.append(context, link("Open issue ↗", issue.url || (data.pipeline.projectUrl ? `${data.pipeline.projectUrl}/-/issues/${encodeURIComponent(iid)}` : null)));
  group.append(el("p", issue.issueState ? `Tracker status: ${issue.issueState}. Issue state does not establish completion, deployment or staging verification.` : "Tracker status unknown. No product or deployment status is inferred.", "footnote"));
  if (issue.metadata?.provenance?.observedAt) group.append(el("p", `Metadata observed ${date(issue.metadata.provenance.observedAt)} · ${issue.metadata.provenance.source}`, "test-meta"));
  if (issue.annotation?.state === "available") {
    const annotation = issue.annotation;
    group.append(el("p", `Planning annotation recorded ${date(annotation.provenance.observedAt)} · config version ${annotation.provenance.commit?.slice(0, 8) || "Unknown"}. This is separate from issue tracker metadata.`, "test-meta"));
    group.append(repositoryLink("Annotation configuration ↗", annotation.provenance.source, annotation.provenance.commit), el("span", " · "), repositoryLink("Planning evidence ↗", annotation.evidenceSource.source, annotation.evidenceSource.commit));
  }
  for (const test of tests) group.append(testRow(test));
  return group;
}
function renderTests() {
  const query = byId("search").value.toLowerCase().trim();
  const status = byId("status-filter").value;
  const component = byId("component-filter").value;
  const tests = data.tests.filter(
    (test) =>
      (status === "all" ||
        (status === "attention"
          ? ["xfailed", "failed", "xpassed", "error"].includes(test.status)
          : status === "unexpected"
            ? ["failed", "xpassed", "error"].includes(test.status)
          : test.status === status)) &&
      (component === "all" || test.component === component) &&
      [test.id, test.reason, test.component, ...(test.issues || []).flatMap((id) => {
        const issue = issueMetadata.get(String(id));
        return [`#${id}`, issue?.title, issue?.impact, issue?.owner, issue?.nextStep];
      })]
        .join(" ")
        .toLowerCase()
        .includes(query),
  );
  tests.sort(
    (a, b) =>
      Number(a.issues?.[0] || Infinity) - Number(b.issues?.[0] || Infinity) ||
      a.id.localeCompare(b.id),
  );
  const groups = new Map();
  const orphans = [];
  for (const test of tests) {
    if (!test.issues?.length) orphans.push(test);
    for (const iid of new Set(test.issues || [])) {
      if (!groups.has(iid)) groups.set(iid, []);
      groups.get(iid).push(test);
    }
  }
  byId("test-list").replaceChildren(...[...groups.entries()].map(([iid, results]) => issueGroup(iid, results)));
  if (orphans.length) {
    const orphanGroup = el("details", undefined, "issue-group orphan-group");
    orphanGroup.append(el("summary", `No issue link · ${orphans.length} ${orphans.length === 1 ? "test" : "tests"}`), el("p", "These results have no issue reference. Review their test evidence and link the owning issue.", "footnote"));
    for (const test of orphans) orphanGroup.append(testRow(test));
    byId("test-list").append(orphanGroup);
  }
  byId("result-count").textContent =
    `${tests.length} of ${data.tests.length} unique reported tests · ${groups.size} issue ${groups.size === 1 ? "group" : "groups"}`;
  if (!tests.length)
    byId("test-list").append(
      el(
        "p",
        data.tests.length
          ? "No tests match these filters."
          : "No test results reported yet.",
        "empty",
      ),
    );
}
for (const id of ["search", "status-filter", "component-filter"])
  byId(id).addEventListener("input", renderTests);
byId("issue-count").textContent = `(${data.issueChecks.length})`;
for (const test of data.issueChecks) byId("diagnostics").append(testRow(test));
renderTests();

const sprint = data.sprint;
function repositoryLink(text, source, commit) {
  if (/^https?:\/\//.test(source || "")) return link(text, source);
  const [path, anchor] = (source || "").split("#");
  return link(text, path && commit && data.pipeline.projectUrl ? `${data.pipeline.projectUrl}/-/blob/${encodeURIComponent(commit)}/${path.split("/").map(encodeURIComponent).join("/")}${anchor ? `#${encodeURIComponent(anchor)}` : ""}` : null);
}
const featureRegister = data.features;
const featureEntries = [];
function featureFacts(feature) {
  const selected = feature.testEvidence?.tests || [];
  const missing = feature.testEvidence?.missing || [];
  const linkedIssues = new Set(feature.issues.map(String));
  return {
    selected,
    missing,
    total: selected.length + missing.length,
    passed: selected.filter((test) => test.status === "passed").length,
    staging: deployed && feature.stagingVerification?.provenance?.commit === deployed.commit ? feature.stagingVerification : {state: "unknown", reason: "No explicit verification for the currently observed staging version."},
    pending: data.tests.filter((test) => ["xfailed", "failed", "error", "xpassed"].includes(test.status) && (test.issues || []).some((iid) => linkedIssues.has(String(iid)))),
  };
}
if (!featureRegister || featureRegister.state !== "available") {
  byId("features").append(el("p", featureRegister?.reason || "Feature register unavailable. Development and staging verification remain unknown.", featureRegister?.state === "invalid" ? "notice" : "empty"));
} else for (const feature of featureRegister.items) {
  const card = el("article", undefined, "feature-card");
  card.dataset.feature = feature.id;
  card.append(el("h3", feature.title), el("p", `${feature.team || "Team unknown"} (documented responsibility) · Owner: ${feature.owner || "Unknown"}`, "footnote"));
  const statuses = el("div", undefined, "feature-statuses");
  const details = el("details");
  const facts = featureFacts(feature);
  const { selected, missing, total, passed, staging: stagingCheck, pending: linkedPending } = facts;
  const progress = el("div", undefined, "feature-progress");
  const headline = el("p", undefined, "check-count");
  headline.append(el("strong", total ? `${passed}/${total}` : "—"), el("span", "selected checks passed"));
  progress.append(headline, resultBar(selected, missing.length));
  const outcomes = resultStatuses.filter((status) => status !== "passed").map((status) => {
    const count = selected.filter((test) => test.status === status).length;
    return count ? `${count} ${labels[status].toLowerCase()}` : null;
  }).filter(Boolean);
  progress.append(el("p", total ? `${selected.length} reported${missing.length ? ` · ${missing.length} missing` : ""}${outcomes.length ? ` · ${outcomes.join(" · ")}` : ""}` : "No selected test evidence available", "test-meta"));
  const levels = [...new Set(selected.map((test) => test.level).filter(Boolean))].sort();
  if (levels.length) progress.append(el("p", `Selected evidence: ${levels.map((level) => `L${level}`).join(" / ")}`, "feature-levels"));
  const states = el("div", undefined, "feature-states");
  for (const [name, state, text] of [["Development", feature.development?.state, feature.development?.state?.replaceAll("_", " ") || "Unknown"], ["Staging", stagingCheck.state, stagingCheck.state === "passed" ? "Recorded pass" : stagingCheck.state === "failed" ? "Recorded failure" : "Not verified"]]) {
    const row = el("p");
    row.append(el("span", name), el("strong", text, `state-label ${state || "unknown"}`));
    states.append(row);
  }
  card.append(progress, states);
  const linkedIssues = new Set(feature.issues.map(String));
  if (linkedPending.length) {
    const pending = el("p", undefined, "feature-pending");
    pending.append(el("span", `${linkedPending.length} linked ${linkedPending.length === 1 ? "check needs" : "checks need"} attention · `));
    for (const iid of new Set(linkedPending.flatMap((test) => test.issues || []).map(String).filter((iid) => linkedIssues.has(iid)))) {
      const issueLink = el("a", `#${iid} ↗`);
      issueLink.href = "#blockers";
      issueLink.addEventListener("click", (event) => revealTests("attention", iid, event));
      pending.append(issueLink, el("span", " "));
    }
    card.append(pending);
  }
  for (const [name, value, prefix] of [["Development declaration", feature.development, "Documented"], ["Selected checks", feature.testEvidence, "Selected checks"], ["Staging verification", stagingCheck, "Historical staging check"]]) {
    const column = el("div");
    column.append(el("h4", name), el("span", `${prefix}: ${value?.state?.replaceAll("_", " ") || "unknown"}`, `badge ${value?.state || "unknown"}`));
    if (value?.provenance?.commit) column.append(el("p", `Version ${value.provenance.commit.slice(0, 8)}`, "test-meta"));
    if (value?.provenance?.observedAt) column.append(el("p", date(value.provenance.observedAt), "test-meta"));
    if (value?.reason) details.append(el("p", `${name}: ${value.reason}`, "footnote"));
    statuses.append(column);
  }
  details.append(statuses);
  const featureSummary = el("summary", "Explore checks & sources ↗");
  featureSummary.setAttribute("aria-label", `Explore checks and sources for ${feature.title}`);
  details.prepend(featureSummary);
  details.append(el("p", `Requirements: ${feature.requirements.join(", ")} · ${feature.requirementsSource.numbering}`, "footnote"));
  details.append(repositoryLink("Requirement and responsibility source ↗", `${feature.requirementsSource.path}#teams`, feature.requirementsSource.commit), el("span", " · "), repositoryLink("Development declaration source ↗", feature.development.provenance.source, feature.development.provenance.commit));
  const issueLinks = el("p", undefined, "issue-links");
  for (const iid of feature.issues) issueLinks.append(link(`#${iid}`, data.pipeline.projectUrl ? `${data.pipeline.projectUrl}/-/issues/${encodeURIComponent(iid)}` : null));
  details.append(issueLinks, el("p", `Demo path: ${feature.demo || "Unknown · no documented demo path"}`, "footnote test-name"));
  if (feature.stagingVerification.provenance?.source) details.append(link("Historical staging verification source ↗", feature.stagingVerification.provenance.source));
  if (feature.historicalStagingVerification) {
    const previous = feature.historicalStagingVerification;
    details.append(el("p", `Earlier version ${previous.provenance?.commit?.slice(0, 8) || "Unknown"}: ${previous.state} at ${date(previous.provenance?.observedAt)}. This does not verify the current staging version.`, "footnote"), link("Earlier verification source ↗", previous.provenance?.source));
  }
  for (const test of feature.testEvidence.tests) details.append(testRow(test));
  for (const test of feature.testEvidence.missing) details.append(el("p", `Missing selected check: ${test.job} / ${test.id}`, "test-meta test-name"));
  card.append(details);
  byId("features").append(card);
  featureEntries.push({ card, facts });
}
if (!sprint || sprint.state === "not_configured") {
  byId("sprint").append(
    el(
      "p",
      "No sprint baseline configured. Choose the sprint issues and capture a complete report to start comparing progress.",
      "empty",
    ),
  );
} else if (sprint.state !== "available") {
  byId("sprint").append(
    el(
      "p",
      "Sprint baseline is invalid. Review the sprint configuration before interpreting progress.",
      "notice",
    ),
  );
} else {
  byId("sprint").append(
    el(
      "p",
      `${sprint.id} · Baseline ${date(sprint.capturedAt)} · Issues ${sprint.issues.map((id) => `#${id}`).join(", ")}`,
      "deploy-detail",
    ),
  );
  byId("sprint").append(el("p", `Goal: ${sprint.goal || "Unknown · not recorded"} · Dates: ${sprint.startsOn || "Unknown"} — ${sprint.endsOn || "Unknown"}`, "deploy-detail"));
  if (sprint.scopeChanges) byId("sprint").append(el("p", `Scope since baseline · Added: ${sprint.scopeChanges.added.map((id) => `#${id}`).join(", ") || "None"} · Removed: ${sprint.scopeChanges.removed.map((id) => `#${id}`).join(", ") || "None"}. Removed scope is not resolved work.`, "footnote"));
  const titles = {
    resolved: "Now passing",
    newExpectedFailures: "New expected failures",
    remaining: "Still expected to fail",
    removed: "Removed tests",
    skipped: "Skipped / not run",
    unreported: "Missing evidence",
    regressions: "Failures / unexpected passes",
    newPassingChecks: "New passing checks",
    recoveredChecks: "Recovered checks",
  };
  for (const [key, title] of Object.entries(titles)) {
    const detail = el("details");
    detail.append(el("summary", `${title} (${(sprint.groups[key] || []).length})`));
    for (const result of sprint.groups[key] || []) detail.append(testRow(result));
    byId("sprint").append(detail);
  }
  byId("sprint").append(
    el(
      "p",
      "Removed, skipped and unreported tests are separate from resolved work. Only an expected failure that now passes counts as resolved.",
      "footnote",
    ),
  );
}

const history = data.history;
const latestChange = history?.state === "available" ? history.entries.at(-1) : null;
if (latestChange?.delta) {
  const groups = latestChange.delta.groups;
  byId("recent-changes").append(el("p", `Since ${date(latestChange.delta.from)}: ${(groups.resolved || []).length} expected failures now passing · ${(groups.recoveredChecks || []).length} recovered checks · ${(groups.regressions || []).length} new regressions.`, "deploy-detail"));
  if (latestChange.delta.scopeChanges) byId("recent-changes").append(el("p", `Scope: ${latestChange.delta.scopeChanges.added.length} added / ${latestChange.delta.scopeChanges.removed.length} removed. Scope removal is not delivered work.`, "footnote"));
} else byId("recent-changes").append(el("p", latestChange ? "First dated report recorded; a previous observation is needed for changes." : "Changes since the previous report are unknown until retained report history is available.", "empty"));
if (!history || history.state !== "available" || !history.entries.length) byId("history").append(el("p", history?.reason || "No dated report history available.", history?.state === "invalid" ? "notice" : "empty"));
else for (const entry of [...history.entries].reverse()) {
  const detail = el("details", undefined, "history-entry");
  detail.append(el("summary", `${date(entry.snapshotAt)} · Pipeline ${entry.pipeline.id} · ${entry.pipeline.commit.slice(0, 8)}`));
  detail.append(el("p", `Stored ${date(entry.capturedAt)} · ${entry.sprint?.sprintId || "No active sprint scope"} · Source ${entry.source}. Snapshot time is separate from individual test observation times.`, "footnote"));
  if (!entry.delta) detail.append(el("p", "First recorded observation; no previous report delta.", "empty"));
  else {
    detail.append(el("p", `Since ${date(entry.delta.from)} · All reported tests, independent of sprint scope.`, "footnote"));
    const names = {resolved: "Expected failures now passing", newExpectedFailures: "New expected failures", regressions: "New regressions", recoveredChecks: "Recovered checks", newPassingChecks: "New passing checks", remainingFailures: "Failures still present", removed: "Removed checks", skipped: "Skipped / not run", unreported: "Missing evidence"};
    for (const [key, title] of Object.entries(names)) {
      const results = entry.delta.groups[key] || [];
      const group = el("details");
      group.append(el("summary", `${title} (${results.length})`));
      for (const test of results) group.append(testRow(test));
      detail.append(group);
    }
    if (entry.delta.scopeChanges) detail.append(el("p", `Explicit scope change · Added: ${entry.delta.scopeChanges.added.join(", ") || "None"} · Removed: ${entry.delta.scopeChanges.removed.join(", ") || "None"}`, "footnote"));
  }
  for (const deployment of entry.deploymentsObserved) detail.append(el("p", `Newly observed successful deployment record: ${deployment.commit.slice(0, 8)} · ${date(deployment.finishedAt)}. This does not verify new product functionality.`, "deploy-detail"));
  byId("history").append(detail);
}

// Evidence is captured by the builder. The offline page never probes staging.
for (const level of ["1", "2", "3"]) {
  const tests = data.tests.filter((test) => test.level === level);
  const sources = data.sources.filter((source) => source.included && source.level === level);
  const card = el("div", undefined, "evidence-card");
  card.append(el("h3", `Level ${level}`));
  if (sources.length && sources.every((source) => source.state === "not_required")) card.append(el("p", "Not required for this pipeline", "muted"));
  else if (!sources.some((source) => source.state === "available")) card.append(el("p", "No results reported", "muted"));
  else {
    for (const status of ["passed", "failed", "xfailed", "xpassed", "error", "skipped", "not_run"]) {
      const count = tests.filter((test) => test.status === status).length;
      if (count) card.append(el("p", `${count} ${labels[status].toLowerCase()}`));
    }
    if (sources.some((source) => source.state !== "available")) card.append(el("p", "Partial evidence", "muted"));
  }
  byId("test-levels").append(card);
}
const coverage = data.coverage;
if (coverage?.state === "available") {
  const metrics = el("div", undefined, "coverage-metrics");
  for (const [key, title] of [["lines", "Lines"], ["branches", "Branches"]]) {
    const metric = coverage[key];
    const card = el("div");
    card.append(el("strong", metric.percent === null ? "N/A" : `${metric.percent}%`), el("p", `${title} · ${metric.covered} / ${metric.total}`));
    metrics.append(card);
  }
  const sourceJob = data.pipeline.jobs.find((job) => job.name === coverage.job);
  byId("coverage").append(metrics, el("p", `Scope: ${coverage.job} · measured ${date(coverage.measuredAt)}`, "footnote"), link("Source job ↗", sourceJob?.web_url));
  const report = el("a", "Download coverage XML ↓");
  report.href = "coverage.xml";
  report.download = "coverage.xml";
  byId("coverage").append(report);
} else byId("coverage").append(el("p", coverage?.reason || "Code coverage is not measured in this pipeline.", coverage?.state === "invalid" ? "notice" : "empty"));
const health = data.operations?.health;
let renderedHealth;
function healthSource(text, source) {
  const job = /^jobs\/(\d+)\//.exec(source || "");
  return link(text, job && data.pipeline.projectUrl ? `${data.pipeline.projectUrl}/-/jobs/${job[1]}` : null);
}
function renderHealth() {
  const expired = Boolean(health?.expiresAt && Date.now() > Date.parse(health.expiresAt));
  const signature = `${expired}:${health?.checkedAt || "unknown"}`;
  if (signature === renderedHealth) return;
  renderedHealth = signature;
  byId("health").replaceChildren();
  byId("health-evidence").replaceChildren();
  for (const [key, name] of [["api", "API"], ["database", "Database"], ["access", "HTTPS / access control"], ["flow", "Read-only event flow"]]) {
    const check = health?.checks?.[key];
    const historical = check?.scope === "deployment";
    const state = historical ? "unknown" : expired ? "stale" : check?.state || "unknown";
    const card = el("div", undefined, "evidence-card");
    card.dataset.check = key;
    const text = {passed: "Passed", failed: "Failed", stale: "Stale", unknown: "Not verified"}[state] || "Not verified";
    card.append(el("h3", name), el("span", text, `badge ${state}`));
    const observed = check?.lastResult || check?.state;
    if (observed && observed !== "unknown") card.append(el("p", `${historical ? "Historical deployment result" : "Endpoint observed"}: ${observed}${!health?.versionVerified ? " · runtime version unverified" : ""}`, "footnote"));
    if (check?.reason) card.append(el("p", check.reason, "footnote"));
    if (check?.provenance?.observedAt) card.append(el("p", date(check.provenance.observedAt), "test-meta"));
    if (check?.provenance?.source) card.append(healthSource("Check source ↗", check.provenance.source));
    byId("health").append(card);
  }
  if (health?.checkedAt) byId("health-evidence").append(el("span", `Observed ${date(health.checkedAt)}. ${expired ? "Evidence expired; a new probe is required. " : ""}${health.reason || ""} `));
  else byId("health-evidence").append(el("span", "No authenticated health-check evidence is available for a verified runtime version. "));
  if (health?.runtime?.imageRef) byId("health-evidence").append(el("span", `Checked runtime image: ${health.runtime.imageRef}. Commit: ${health.checkedCommit?.slice(0, 8) || "Unknown"}. `));
  for (const source of health?.runtimeSources || []) byId("health-evidence").append(healthSource(`Runtime source · ${date(source.observedAt)} ↗ `, source.source));
}
renderHealth();
setInterval(renderHealth, 60000);
// Nightly quality (#420, #1073): one row per NFR with a trend chart that grows in place.
const nightly = data.nightly;
const nightlyStates = { met: ["passed", "Met"], missed: ["failed", "Missed"], none: ["not_run", "Not measured"] };
const nightlyDay = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", timeZone: "Europe/Stockholm" });
const nightlyMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const nightlySmallHeight = 40;
function nightlyState(results) {
  const assessed = results.filter((met) => met === true || met === false);
  if (!assessed.length) return "none";
  return assessed.includes(false) ? "missed" : "met";
}
const nightlyBadge = (state) => el("span", nightlyStates[state][1], `badge ${nightlyStates[state][0]}`);
const nightlyValue = (value, unit) => value === null || value === undefined ? "Not measured" : `${value}${unit ? ` ${unit}` : ""}`;
const nightlyNights = (report) => report.history?.length ? report.history
  : [{ measuredAt: report.measuredAt, metrics: report.metrics.map(({ suite, name, value, met }) => ({ suite, name, value, met })) }];
const nightlyAbout = (metrics) => [[...new Set(metrics.map((metric) => metric.wt).filter(Boolean))].map((wt) => `W-T ${wt}`).join(", "), [...new Set(metrics.map((metric) => metric.suite))].join(", ")].filter(Boolean).join(" · ");
function nightlyRows(report) {
  const groups = new Map();
  for (const metric of report.metrics) {
    const requirement = metric.requirement?.match(/NFR-\d+/)?.[0];
    if (!requirement) continue; // Only NFR measurements are shown; the rest stays in the report.
    if (metric.suite === "stress") continue; // stress has its own rows (stressRows)
    if (!groups.has(requirement)) groups.set(requirement, []);
    groups.get(requirement).push(metric);
  }
  const nights = nightlyNights(report);
  return [...groups].sort(([a], [b]) => a.localeCompare(b, "en", { numeric: true })).map(([requirement, metrics]) => {
    const max = metrics.find((metric) => / max$/.test(metric.name) && metric.unit === "s" && metric.met !== null);
    const lines = max ? { max, p95: metrics.find((metric) => metric.name === max.name.replace(/max$/, "p95")), p50: metrics.find((metric) => metric.name === max.name.replace(/max$/, "p50")) } : null;
    const limit = Number(max?.target?.match(/[\d.]+/)?.[0]);
    const lookup = (night, metric) => metric && night.metrics.find((item) => item.suite === metric.suite && item.name === metric.name);
    return {
      requirement,
      metrics,
      lines,
      limit: Number.isFinite(limit) ? limit : null,
      id: `nightly-${requirement.toLowerCase()}`,
      title: metrics.find((metric) => metric.group)?.group || requirement,
      statement: report.requirements?.[requirement], // from the system specification (#1191)
      about: nightlyAbout(metrics),
      state: nightlyState(metrics.map((metric) => metric.met)),
      nights: nights.map((night) => ({
        at: night.measuredAt,
        state: nightlyState(metrics.map((metric) => lookup(night, metric)?.met ?? null)),
        values: lines ? Object.fromEntries(Object.entries(lines).map(([key, metric]) => [key, lookup(night, metric)?.value ?? null])) : null,
        missed: metrics.filter((metric) => lookup(night, metric)?.met === false).map((metric) => metric.name),
      })),
    };
  });
}
// Stress (#1195, #1303): one row per load dimension, from its limits "<dimension>: highest
// level held", "...: first level broken" and "...: first level not run (time budget)". The
// history keeps values by suite and name, so each name carries its dimension.
const stressNames = { held: "highest level held", broken: "first level broken", notRun: "first level not run (time budget)" };
// What each dimension measures, behind the (i) button by its name.
const stressMeasures = {
  "Replay speed": "Stress testing for faster replay of the same recorded input.",
  Cameras: "Stress testing for different numbers of cameras.",
  "Tracks per second": "Stress testing for different numbers of tracks per second.",
  "Frames per second per camera": "Stress testing for different frame rates per camera.",
  "UI users": "Stress testing for different numbers of UI users.",
};
const stressLevel = (value, unit) => value === null || value === undefined ? "Not measured" : unit === "x" ? `${value}x` : `${value}${unit ? ` ${unit}` : ""}`;
function stressRows(report) {
  const groups = new Map();
  for (const metric of report.metrics) {
    if (metric.suite !== "stress" || !metric.group) continue;
    if (!groups.has(metric.group)) groups.set(metric.group, []);
    groups.get(metric.group).push(metric);
  }
  const nights = nightlyNights(report);
  return [...groups].map(([group, metrics]) => {
    const title = group.replace(/^Stress · /, "");
    const names = Object.fromEntries(Object.entries(stressNames).map(([key, name]) => [key, `${title}: ${name}`]));
    const metric = (key) => metrics.find((item) => item.name === names[key]);
    const levels = (find) => Object.fromEntries(Object.keys(stressNames).map((key) => [key, find(key)?.value ?? null]));
    const recorded = nights.map((night) => ({
      at: night.measuredAt,
      ...levels((key) => night.metrics.find((item) => item.suite === "stress" && item.name === names[key])),
    }));
    // The chart starts at the dimension's first recorded night: earlier nights predate the suite.
    const first = recorded.findIndex((night) => night.held !== null || night.broken !== null || night.notRun !== null);
    return {
      kind: "stress",
      requirement: "NFR-004",
      metrics,
      lines: null,
      id: `nightly-stress-${title.toLowerCase().replace(/[^a-z0-9]+/g, "-")}`,
      title,
      measures: stressMeasures[title],
      statement: report.requirements?.["NFR-004"],
      about: nightlyAbout(metrics),
      state: "none",
      unit: metric("held")?.unit || metric("broken")?.unit || "",
      checks: metric("broken")?.what?.match(/^Broken by: ([^.]+)\./)?.[1] || null,
      last: levels(metric),
      nights: first === -1 ? recorded.slice(-1) : recorded.slice(first),
    };
  });
}
function stressHeadline(row) {
  const { held, broken, notRun } = row.last;
  if (held === null && broken === null && notRun === null) return "Not measured";
  const parts = [held === null ? "Held no level" : `Held ${stressLevel(held, row.unit)}`];
  if (broken !== null) parts.push(`broke at ${stressLevel(broken, row.unit)}${row.checks ? ` (${row.checks})` : ""}`);
  else if (notRun !== null) parts.push(`time budget ran out at ${stressLevel(notRun, row.unit)}`);
  else parts.push("every level held");
  return parts.join(" · ");
}
// Detection quality (#1197) and statistical quality (#1198), shown by #1199: one row per
// "Detection quality · <detector>" or "Statistical quality · <detector>" group. Each name
// starts with the detector, because the history keeps values by suite and name only.
function nightlyGroups(report, prefix) {
  const groups = new Map();
  for (const metric of report.metrics) {
    if (!metric.group?.startsWith(prefix)) continue;
    const detector = metric.group.slice(prefix.length);
    if (!metric.name.startsWith(`${detector}, `)) continue;
    if (!groups.has(detector)) groups.set(detector, []);
    groups.get(detector).push(metric);
  }
  return [...groups];
}
// read(find) gives a night's chart values and tooltip notes; the chart starts at the first
// night with a value, as earlier nights predate the suite.
function seriesNights(report, metrics, read) {
  const recorded = nightlyNights(report).map((night) => ({
    at: night.measuredAt,
    ...read((name) => night.metrics.find((item) => item.suite === metrics[0].suite && item.name === name)),
  }));
  const first = recorded.findIndex((night) => Object.values(night.values).some((value) => value !== null));
  return first === -1 ? recorded.slice(-1) : recorded.slice(first);
}
const nightlySlug = (text) => text.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
const nightlyCount = (value, one, many) => `${value} ${value === 1 ? one : many}`;
function detectionRows(report) {
  return nightlyGroups(report, "Detection quality · ").map(([detector, metrics]) => {
    // "<detector>, <source>: <count>", e.g. "long_dwell (rule), Scenarios: recall".
    const sources = [...new Set(metrics.map((metric) => metric.name.slice(detector.length + 2).replace(/: [^:]*$/, "")))];
    const read = (find) => {
      const value = (source, key) => find(`${detector}, ${source}: ${key}`)?.value ?? null;
      const sum = (key) => {
        const found = sources.map((source) => value(source, key)).filter((item) => item !== null);
        return found.length ? found.reduce((total, item) => total + item, 0) : null;
      };
      return {
        values: { falseAlarms: sum("false alarms"), misses: sum("misses") },
        recalls: sources.map((source) => [source, value(source, "recall")]).filter(([, recall]) => recall !== null),
        notes: sources.filter((source) => value(source, "hits") !== null)
          .map((source) => `${source}: recall ${value(source, "recall") ?? "empty"} · precision ${value(source, "precision") ?? "empty"}`),
      };
    };
    const last = read((name) => metrics.find((metric) => metric.name === name));
    const { falseAlarms, misses } = last.values;
    const lowest = last.recalls.reduce((low, item) => (!low || item[1] < low[1] ? item : low), null);
    const headline = falseAlarms === null && misses === null ? "Not measured" : [
      nightlyCount(falseAlarms ?? 0, "false alarm", "false alarms"),
      nightlyCount(misses ?? 0, "miss", "misses"),
      ...(lowest ? [`recall ${lowest[1]} (${lowest[0]})`] : []),
    ].join(" · ");
    return {
      kind: "detection",
      requirement: "",
      metrics,
      lines: null,
      id: `nightly-detection-${nightlySlug(detector)}`,
      title: detector,
      about: nightlyAbout(metrics),
      state: "none",
      series: [{ key: "falseAlarms", label: "False alarms", cls: "false-alarms" }, { key: "misses", label: "Misses", cls: "misses" }],
      headline,
      footnote: "The chart shows the false alarms and misses each night, summed over the sources. n/m means nothing was recorded that night.",
      nights: seriesNights(report, metrics, read),
    };
  });
}
const statisticalChecks = { b: "B: false alarms, true baseline", c: "C: false alarms, learned baseline" };
function statisticalRows(report) {
  return nightlyGroups(report, "Statistical quality · ").map(([detector, metrics]) => {
    const name = (check) => `${detector}, ${check}`;
    const metric = (check) => metrics.find((item) => item.name === name(check));
    // Check A and recall per size go in the tooltip, as "<detector>, A: learned vs calculated".
    const notes = metrics.filter((item) => /, (A: learned vs calculated|recall at size .+)$/.test(item.name))
      .map((item) => [item.name.slice(detector.length + 2), item.unit]);
    const read = (find) => ({
      values: { b: find(name(statisticalChecks.b))?.value ?? null, c: find(name(statisticalChecks.c))?.value ?? null },
      notes: notes.map(([check, unit]) => [check, unit, find(name(check))?.value ?? null])
        .filter(([, , value]) => value !== null).map(([check, unit, value]) => `${check}: ${value}${unit === "%" ? " %" : ""}`),
    });
    // The cause and the interval are in target texts, which the history does not keep.
    const cause = metric("likely cause")?.target || null;
    const c = metric(statisticalChecks.c);
    const interval = c?.target?.match(/99 % interval (.+)$/)?.[1];
    const headline = [
      ...(cause ? [`Likely cause: ${cause}`] : []),
      ...(c && c.value !== null ? [`C ${nightlyValue(c.value, c.unit)}${interval ? ` (99 % interval ${interval})` : ""}`] : []),
    ].join(" · ") || "Not measured";
    return {
      kind: "statistical",
      requirement: "",
      metrics,
      lines: null,
      id: `nightly-statistical-${nightlySlug(detector)}`,
      title: detector,
      about: nightlyAbout(metrics),
      state: "none",
      series: [{ key: "b", label: "B: true baseline", cls: "check-b" }, { key: "c", label: "C: learned baseline", cls: "check-c" }],
      headline,
      lastNote: cause ? `Likely cause: ${cause}` : null,
      footnote: "The chart shows the false alarms of checks B and C each night, summed over the seeds. n/m means nothing was recorded that night. Only the latest night names the likely cause: the history keeps values only.",
      nights: seriesNights(report, metrics, read),
    };
  });
}
function nightlyHeadline(row) {
  if (row.kind === "stress") return stressHeadline(row);
  if (row.series) return row.headline;
  if (row.lines) return row.lines.max.value === null ? "Not measured" : `max ${row.lines.max.value} s · target ${row.lines.max.target}`;
  const assessed = row.metrics.filter((metric) => metric.met !== null);
  const missed = assessed.find((metric) => metric.met === false);
  if (missed) return `${missed.name}: ${nightlyValue(missed.value, missed.unit)}`;
  return assessed.length ? `${assessed.length} of ${assessed.length} targets met` : "Not measured";
}
// The points of each stretch of measured nights; a night without a value breaks the line.
const nightlyRuns = (row, value) => row.nights.reduce((parts, night, index) => {
  if (value(night) === null) parts.push([]);
  else parts.at(-1).push([row.x(index), row.y(value(night))]);
  return parts;
}, [[]]).filter((part) => part.length);
// One drawing for both sizes: the same marks, with axis labels and p95/p50 fading in as it grows.
function drawNightly(row, box) {
  const width = box.clientWidth;
  const height = box.clientHeight;
  const grown = Math.max(0, Math.min(1, (height - nightlySmallHeight) / (row.openHeight - nightlySmallHeight)));
  const between = (small, large) => small + (large - small) * grown;
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("aria-hidden", "true");
  const node = (tag, attributes, text) => {
    const item = document.createElementNS(svg.namespaceURI, tag);
    for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
    if (text !== undefined) item.textContent = text;
    svg.append(item);
    return item;
  };
  const count = row.nights.length;
  const label = (index) => (index % 5 === 0 || index === count - 1) && node("text", { x: row.x(index), y: height - 6, "text-anchor": "middle", class: "nightly-axis", opacity: grown }, nightlyDay.format(new Date(row.nights[index].at)));
  if (row.kind === "stress") {
    // Only the highest level held, as straight lines between the nights, against the levels it held.
    const pad = { left: between(4, 76), right: between(4, 26), top: between(6, 14), bottom: between(6, 24) };
    const levels = [...new Set(row.nights.map((night) => night.held).filter((value) => value !== null))].sort((a, b) => a - b);
    const rank = new Map(levels.map((value, index) => [value, index]));
    row.x = (index) => count === 1 ? width / 2 : pad.left + index * (width - pad.left - pad.right) / (count - 1);
    row.y = (value) => value === null || !rank.has(value) ? height - pad.bottom : height - pad.bottom - (levels.length === 1 ? 0.5 : rank.get(value) / (levels.length - 1)) * (height - pad.top - pad.bottom);
    for (const value of levels) {
      node("line", { x1: pad.left, x2: width - pad.right, y1: row.y(value), y2: row.y(value), class: "nightly-grid", opacity: grown });
      node("text", { x: pad.left - 8, y: row.y(value) + 3.5, "text-anchor": "end", class: "nightly-axis", opacity: grown }, stressLevel(value, row.unit));
    }
    row.nights.forEach((_, index) => label(index));
    const runs = nightlyRuns(row, (night) => night.held);
    for (const part of runs) node("path", { d: `M${part.join(" L")}`, class: "nightly-line held", "stroke-width": between(1.5, 2), fill: "none" });
    row.nights.forEach((night, index) => {
      if (night.held === null) { node("text", { x: row.x(index), y: height - pad.bottom - 6, "text-anchor": "middle", class: "nightly-axis", opacity: grown }, night.broken === null && night.notRun === null ? "n/m" : "none"); return; }
      if (index === count - 1 || runs.some((part) => part.length === 1 && part[0][0] === row.x(index))) node("circle", { cx: row.x(index), cy: row.y(night.held), r: between(3, 4.5), class: "nightly-dot" });
    });
  } else if (row.series) {
    // Counts per night, one line per series, against whole numbers from 0.
    const pad = { left: between(4, 40), right: between(4, 26), top: between(4, 14), bottom: between(4, 24) };
    const highest = Math.max(1, ...row.nights.flatMap((night) => row.series.map(({ key }) => night.values[key])).filter((value) => value !== null));
    const step = Math.ceil(highest / 4);
    const top = step * Math.ceil(highest / step);
    row.x = (index) => count === 1 ? width / 2 : pad.left + index * (width - pad.left - pad.right) / (count - 1);
    row.y = (value) => height - pad.bottom - value / top * (height - pad.top - pad.bottom);
    for (let value = 0; value <= top; value += step) {
      node("line", { x1: pad.left, x2: width - pad.right, y1: row.y(value), y2: row.y(value), class: "nightly-grid", opacity: grown });
      node("text", { x: pad.left - 8, y: row.y(value) + 3.5, "text-anchor": "end", class: "nightly-axis", opacity: grown }, String(value));
    }
    row.nights.forEach((_, index) => label(index));
    for (const { key, cls } of row.series) {
      const runs = nightlyRuns(row, (night) => night.values[key]);
      for (const part of runs) node("path", { d: `M${part.join(" L")}`, class: `nightly-line ${cls}`, "stroke-width": between(1.5, 2), fill: "none" });
      row.nights.forEach((night, index) => {
        if (night.values[key] !== null && (index === count - 1 || runs.some((part) => part.length === 1 && part[0][0] === row.x(index)))) node("circle", { cx: row.x(index), cy: row.y(night.values[key]), r: between(3, 4.5), class: `nightly-dot ${cls}` });
      });
    }
    row.nights.forEach((night, index) => {
      if (row.series.every(({ key }) => night.values[key] === null)) node("text", { x: row.x(index), y: height - pad.bottom - 6, "text-anchor": "middle", class: "nightly-axis", opacity: grown }, "n/m");
    });
  } else if (row.lines) {
    const pad = { left: between(4, 40), right: between(4, 26), top: between(4, 14), bottom: between(4, 24) };
    const values = row.nights.flatMap((night) => Object.values(night.values)).filter((value) => value !== null);
    const top = Math.ceil(Math.max((row.limit ?? 0) * 1.25, ...values, 0.5) * 2) / 2;
    row.x = (index) => count === 1 ? width / 2 : pad.left + index * (width - pad.left - pad.right) / (count - 1);
    row.y = (value) => height - pad.bottom - value / top * (height - pad.top - pad.bottom);
    const step = top > 4 ? 1 : 0.5;
    for (let value = 0; value <= top + 1e-9; value += step) {
      node("line", { x1: pad.left, x2: width - pad.right, y1: row.y(value), y2: row.y(value), class: "nightly-grid", opacity: grown });
      node("text", { x: pad.left - 8, y: row.y(value) + 3.5, "text-anchor": "end", class: "nightly-axis", opacity: grown }, `${value} s`);
    }
    row.nights.forEach((_, index) => label(index));
    if (row.limit !== null) {
      node("line", { x1: pad.left, x2: width - pad.right, y1: row.y(row.limit), y2: row.y(row.limit), class: "nightly-target" });
      node("text", { x: pad.left + 6, y: row.y(row.limit) - 5, class: "nightly-axis", opacity: grown }, `target ${row.lines.max.target}`);
    }
    const runs = (key) => nightlyRuns(row, (night) => night.values[key]);
    for (const key of ["p50", "p95"]) {
      if (row.lines[key]) for (const part of runs(key)) node("path", { d: `M${part.join(" L")}`, class: `nightly-line ${key}`, opacity: grown, fill: "none" });
    }
    for (const part of runs("max")) {
      if (part.length > 1) node("path", { d: `M${part[0][0]},${height - pad.bottom} L${part.join(" L")} L${part.at(-1)[0]},${height - pad.bottom}Z`, class: "nightly-area" });
      node("path", { d: `M${part.join(" L")}`, class: "nightly-line max", "stroke-width": between(1.5, 2), fill: "none" });
    }
    row.nights.forEach((night, index) => {
      const value = night.values.max;
      if (value === null) { node("text", { x: row.x(index), y: height - pad.bottom - 6, "text-anchor": "middle", class: "nightly-axis", opacity: grown }, "n/m"); return; }
      const over = row.limit !== null && value > row.limit;
      if (over || index === count - 1) node("circle", { cx: row.x(index), cy: row.y(value), r: between(3, 4.5), class: over ? "nightly-dot over" : "nightly-dot" });
    });
  } else {
    const pad = { left: between(0, 40), right: between(0, 26), top: 4, bottom: between(4, 24) };
    const gap = 2;
    const bar = Math.max(1, (width - pad.left - pad.right - gap * (count - 1)) / count);
    const barHeight = Math.min(height - pad.top - pad.bottom, between(32, 46));
    const y = height - pad.bottom - barHeight - between(0, (height - pad.top - pad.bottom - barHeight) / 2);
    row.x = (index) => pad.left + index * (bar + gap) + bar / 2;
    row.y = () => y + barHeight / 2;
    row.nights.forEach((night, index) => {
      node("rect", { x: pad.left + index * (bar + gap), y, width: bar, height: barHeight, rx: 2, class: `nightly-bar ${night.state}` });
      label(index);
    });
  }
  box.querySelector("svg")?.remove();
  box.prepend(svg);
}
function nightlyChart(row) {
  const box = el("div", undefined, "nightly-chart");
  box.tabIndex = 0;
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", `${row.title}, ${row.nights.length} ${row.nights.length === 1 ? "night" : "nights"}. Hover, or use the arrow keys, to read a night.`);
  const tooltip = el("output", undefined, "chart-tooltip");
  tooltip.hidden = true;
  tooltip.id = `${row.id}-value`;
  box.setAttribute("aria-describedby", tooltip.id);
  box.append(tooltip);
  let selected = row.nights.length - 1;
  function show(index, at) {
    selected = Math.max(0, Math.min(row.nights.length - 1, index));
    const night = row.nights[selected];
    const lines = [el("strong", row.kind ? date(night.at) : `${date(night.at)} · ${nightlyStates[night.state][1]}`)];
    if (row.kind === "stress") {
      const parts = [["Held", night.held], ["broke at", night.broken], ["time budget ran out at", night.notRun]].filter(([, value]) => value !== null);
      lines.push(el("span", parts.length ? parts.map(([text, value]) => `${text} ${stressLevel(value, row.unit)}`).join(" · ") : "No values recorded this night"));
      // The history keeps values only, so only the latest night names its checks.
      if (selected === row.nights.length - 1 && night.broken !== null && row.checks) lines.push(el("span", `Broken by: ${row.checks}`));
    } else if (row.series) {
      if (row.series.every(({ key }) => night.values[key] === null)) lines.push(el("span", "No values recorded this night"));
      else lines.push(el("span", row.series.map(({ key, label }) => `${label} ${nightlyValue(night.values[key])}`).join(" · ")));
      for (const note of night.notes) lines.push(el("span", note));
      // The history keeps values only, so only the latest night names the likely cause.
      if (selected === row.nights.length - 1 && row.lastNote) lines.push(el("span", row.lastNote));
    } else if (row.lines) {
      if (night.values.max === null) lines.push(el("span", "No values recorded this night"));
      else for (const key of ["max", "p95", "p50"]) if (row.lines[key]) lines.push(el("span", `${key} ${nightlyValue(night.values[key], "s")}`));
    } else lines.push(el("span", night.missed.length ? `Missed: ${night.missed.join(", ")}` : night.state === "met" ? "Every target met" : "No values recorded this night"));
    tooltip.replaceChildren(...lines);
    tooltip.hidden = false;
    const point = at || { x: row.x(selected), y: row.kind === "stress" ? row.y(night.held) : row.series ? row.y(Math.max(0, ...row.series.map(({ key }) => night.values[key] ?? 0))) : row.lines && night.values.max !== null ? row.y(night.values.max) : row.y(0) };
    tooltip.style.left = `${Math.max(0, Math.min(box.clientWidth - tooltip.offsetWidth, point.x + 12))}px`;
    tooltip.style.top = `${point.y - tooltip.offsetHeight - 12}px`;
  }
  const hide = () => { tooltip.hidden = true; };
  box.addEventListener("pointermove", (event) => {
    const bounds = box.getBoundingClientRect();
    const x = event.clientX - bounds.left;
    let nearest = 0;
    row.nights.forEach((_, index) => { if (Math.abs(row.x(index) - x) < Math.abs(row.x(nearest) - x)) nearest = index; });
    show(nearest, { x, y: event.clientY - bounds.top });
  });
  box.addEventListener("pointerleave", (event) => { if (event.pointerType !== "touch") hide(); });
  box.addEventListener("focus", () => show(selected));
  box.addEventListener("blur", hide);
  box.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { hide(); return; }
    const index = { ArrowLeft: selected - 1, ArrowRight: selected + 1, Home: 0, End: row.nights.length - 1 }[event.key];
    if (index !== undefined) { event.preventDefault(); show(index); }
  });
  return box;
}
// One (i) pattern for measurements and requirements: parts are [heading, body] or plain text.
function nightlyExplanation(label, id, parts) {
  const button = el("button", "i", "info");
  button.type = "button";
  button.setAttribute("aria-label", label);
  button.setAttribute("aria-expanded", "false");
  button.setAttribute("aria-controls", id);
  const text = el("div", undefined, "nightly-explain");
  text.id = id;
  text.hidden = true;
  for (const item of parts) {
    if (typeof item === "string") { text.append(el("p", item)); continue; }
    const part = el("p");
    part.append(el("strong", item[0]), el("span", item[1] || ""));
    text.append(part);
  }
  button.addEventListener("click", () => {
    const open = button.getAttribute("aria-expanded") !== "true";
    button.setAttribute("aria-expanded", String(open));
    text.hidden = !open;
  });
  return [button, text];
}
function nightlyTable(row) {
  const body = el("tbody");
  const colours = row.lines ? new Map(Object.entries(row.lines).filter(([, metric]) => metric).map(([key, metric]) => [metric, key])) : new Map();
  row.metrics.forEach((metric, index) => {
    const name = el("td");
    const label = el("span", undefined, "nightly-measure");
    if (colours.has(metric)) label.append(el("i", undefined, `nightly-key ${colours.get(metric)}`));
    label.append(el("span", metric.name));
    name.append(label);
    if (metric.what) {
      const parts = metric.why ? [["What it shows", metric.what], ["Why it is measured", metric.why]] : [metric.what];
      const [button, text] = nightlyExplanation(`What is ${metric.name}?`, `${row.id}-explain-${index}`, parts);
      label.append(button);
      name.append(text);
    }
    const result = el("td");
    result.append(metric.met === null ? el("span", "Trend only", "nightly-trend") : nightlyBadge(metric.met ? "met" : "missed"));
    const tr = el("tr");
    tr.append(name, el("td", nightlyValue(metric.value, metric.unit)), el("td", metric.target || "—"), result);
    body.append(tr);
  });
  const head = el("tr");
  for (const title of ["Measure (last night)", "Value", "Target", "Result"]) head.append(el("th", title));
  const table = el("table");
  table.append(el("thead"), body);
  table.tHead.append(head);
  const scroll = el("div", undefined, "table-scroll");
  scroll.append(table);
  if (row.lines) scroll.append(el("p", "The coloured dots match the lines in the chart. n/m in the chart means not measured: no value was recorded that night.", "footnote"));
  if (row.series) scroll.append(el("p", row.footnote, "footnote"));
  if (row.kind === "stress") scroll.append(el("p", "The chart shows the highest level held each night, from the first recorded night. none means even the first level broke; n/m means nothing was recorded that night.", "footnote"));
  return scroll;
}
// One row: head, details table and the floating chart; NFR, stress and detection rows share it.
function nightlyRow(row) {
  const stress = row.kind === "stress";
  row.openHeight = row.lines ? 230 : stress || row.series ? 190 : 100;
  row.legendHeight = row.lines || stress ? 18 : 34;
  const item = el("section", undefined, "nightly-row");
  item.setAttribute("aria-label", [row.requirement, row.title].filter(Boolean).join(" "));
  item.style.setProperty("--nightly-space", `${row.legendHeight + row.openHeight + 4}px`);
  const head = el("div", undefined, "nightly-head");
  const name = el("div", undefined, "nightly-name");
  const title = el("div", undefined, "nightly-title");
  title.append(el("h3", row.title));
  const measures = row.measures ? nightlyExplanation(`What does ${row.title} measure?`, `${row.id}-measures`, [row.measures]) : [];
  if (measures.length) title.append(measures[0]);
  name.append(title, el("span", row.about));
  const status = el("div", undefined, "nightly-status");
  status.append(row.kind ? el("span", "Trend only", "nightly-trend") : nightlyBadge(row.state), el("span", nightlyHeadline(row), "nightly-headline"));
  const slot = el("div", undefined, "nightly-slot");
  const toggle = el("button", "Show details", "nightly-toggle");
  toggle.type = "button";
  toggle.setAttribute("aria-expanded", "false");
  toggle.setAttribute("aria-controls", `${row.id}-details`);
  const id = el("div", undefined, "nightly-id");
  id.append(el("span", row.requirement || "—", "nightly-requirement"));
  const statement = row.statement ? nightlyExplanation(`What does ${row.requirement} require?`, `${row.id}-statement`, [row.statement]) : [];
  if (statement.length) id.append(statement[0]);
  head.append(id, name, status, slot, toggle);
  const space = el("div", undefined, "nightly-below nightly-space");
  if (row.series) {
    const legend = el("p", undefined, "nightly-legend");
    for (const { label, cls } of row.series) legend.append(el("span", label, `nightly-legend-${cls}`));
    space.append(legend);
  } else if (!row.lines && !stress) {
    const legend = el("p", undefined, "nightly-legend");
    for (const state of ["met", "missed", "none"]) legend.append(el("span", nightlyStates[state][1], `nightly-legend-${state}`));
    space.append(legend);
  }
  const roll = el("div", undefined, "nightly-below nightly-roll");
  roll.id = `${row.id}-details`;
  roll.inert = true;
  const clip = el("div");
  const inner = el("div", undefined, "nightly-roll-inner");
  inner.append(nightlyTable(row));
  clip.append(inner);
  roll.append(clip);
  const chart = nightlyChart(row);
  item.append(head, ...statement.slice(1), ...measures.slice(1), space, roll, chart);
  const part = { row, item, slot, space, roll, chart, toggle, busy: false };
  toggle.addEventListener("click", () => { if (!part.busy) toggleNightly(part); });
  return part;
}
function renderNightly() {
  const meta = el("p", `Measured ${date(nightly.measuredAt)} · commit ${nightly.pipeline?.commit?.slice(0, 8) || "Unknown"} · `, "footnote");
  meta.append(link("Nightly pipeline ↗", nightly.pipeline?.url));
  const rows = nightlyRows(nightly);
  const met = rows.filter((row) => row.state === "met").length;
  byId("nightly").append(el("p", rows.length ? `${met} of ${rows.length} requirements met their target last night` : "No NFR measurements in the latest night.", "nightly-summary"), meta);
  const parts = [];
  const lists = [];
  const addRows = (list, items) => {
    for (const row of items) {
      const part = nightlyRow(row);
      list.append(part.item);
      parts.push(part);
    }
    lists.push(list);
    byId("nightly").append(list);
  };
  addRows(el("div", undefined, "nightly-rows"), rows);
  // Every section shows its heading, and "No measurements yet" until its suite records values.
  const section = (name, heading, text, lists) => {
    const group = el("div", undefined, `nightly-group ${name}-group`);
    group.append(el("h3", heading), el("p", text, "footnote"));
    if (!lists.some(([, items]) => items.length)) group.append(el("p", "No measurements yet", "nightly-empty"));
    byId("nightly").append(group);
    for (const [subheading, items, list] of lists) {
      if (!items.length) continue;
      if (subheading) byId("nightly").append(el("h4", subheading, "nightly-subheading"));
      addRows(el("div", undefined, `nightly-rows ${list}`), items);
    }
  };
  section("stress", "Stress (NFR-004)", "How far each load dimension scales before a check breaks: trend only, NFR-004 has no capacity target. Each chart shows the highest level held per night.",
    [[null, stressRows(nightly), "stress-rows"]]);
  section("detection", "Detection quality", "How well each detector finds what it should, on labelled data: trend only, no requirement sets a detection rate. Each chart shows the false alarms and misses per night.", [
    [null, detectionRows(nightly), "detection-rows"],
    ["Statistical detectors: checks A, B and C", statisticalRows(nightly), "statistical-rows"],
  ]);
  const place = () => parts.forEach((part) => { if (!part.busy) placeNightly(part); });
  place();
  const observer = new ResizeObserver(place);
  for (const list of lists) observer.observe(list);
}
// The chart floats above the row: an empty slot holds its place when closed, the
// space below when open. The row's own columns never change while it moves.
function nightlyTarget(part, open) {
  const box = part.item.getBoundingClientRect();
  const ref = (open ? part.space : part.slot).getBoundingClientRect();
  return { left: ref.left - box.left, top: ref.top - box.top + (open ? part.row.legendHeight : 0), width: ref.width, height: open ? part.row.openHeight : nightlySmallHeight };
}
const nightlyPixels = (rect) => ({ left: `${rect.left}px`, top: `${rect.top}px`, width: `${rect.width}px`, height: `${rect.height}px` });
function placeNightly(part) {
  Object.assign(part.chart.style, nightlyPixels(nightlyTarget(part, part.item.classList.contains("open"))));
  drawNightly(part.row, part.chart);
}
function toggleNightly(part) {
  const opening = !part.item.classList.contains("open");
  const from = nightlyTarget(part, !opening);
  const to = nightlyTarget(part, opening);
  part.item.classList.toggle("open", opening);
  part.toggle.setAttribute("aria-expanded", String(opening));
  part.toggle.textContent = opening ? "Hide details" : "Show details";
  part.roll.inert = !opening;
  Object.assign(part.chart.style, nightlyPixels(to));
  if (nightlyMotion.matches) { drawNightly(part.row, part.chart); return; }
  part.busy = true;
  const animation = part.chart.animate([nightlyPixels(from), nightlyPixels(to)], { duration: 380, easing: "cubic-bezier(.2,.7,.2,1)" });
  let live = true;
  const frame = () => { drawNightly(part.row, part.chart); if (live) requestAnimationFrame(frame); };
  requestAnimationFrame(frame);
  animation.finished.finally(() => { live = false; part.busy = false; drawNightly(part.row, part.chart); });
}
if (nightly?.metrics) {
  renderNightly();
  for (const suite of nightly.suites.filter((row) => row.state !== "available")) {
    const notice = el("p", `Suite ${suite.suite} has no results this night: `, "notice");
    notice.append(badge(suite.state));
    byId("nightly").append(notice);
  }
} else byId("nightly").append(el("p", "No nightly run recorded yet.", "empty"));
const system = data.system;
if (system?.state === "available") {
  const architecture = system.architecture;
  const source = el("p", undefined, "system-source");
  source.append(link(`${architecture.title} ↗`, architecture.url), el("code", architecture.commit));
  byId("system").append(source);
  for (const [key, title] of [["metadataFlow", "Metadata processing"], ["videoFlow", "Separate video playback"]]) {
    byId("system").append(el("h3", title));
    const flow = el("ol", undefined, `system-flow ${key === "videoFlow" ? "video-flow" : ""}`);
    for (const step of system[key]) {
      const item = el("li");
      item.append(el("h4", step.title), el("p", step.detail), link(`${step.team} · documented responsibility ↗`, step.source));
      flow.append(item);
    }
    byId("system").append(flow);
  }
  byId("system").append(el("p", system.stagingNote, "notice"));
  const ownership = architecture.ownership;
  const owner = el("p", `${ownership.role} owners: ${ownership.people.join(", ") || "Unknown"}. `, "footnote");
  owner.append(link("CODEOWNERS ↗", ownership.url));
  if (ownership.provenance?.commit) owner.append(el("code", ` ${ownership.provenance.commit.slice(0, 8)}`));
  byId("system").append(owner);
} else byId("system").append(el("p", system?.reason || "System documentation metadata is unavailable in this snapshot.", "empty"));
const contact = data.contact;
byId("contact").append(el("p", `Contact · ${contact?.role || "Deployment / infrastructure"}`, "eyebrow"), el("p", contact?.people?.join(", ") || "No deployment owner configured"), link("Ownership and contacts ↗", contact?.url));
const issues = data.operations?.issues;
byId("bugs").append(el("p", "Expected failures describe pending implementation and remain in The work ahead; they are not counted as confirmed bugs.", "footnote"));
const failures = data.tests.filter((test) => ["failed", "error", "xpassed"].includes(test.status)).length;
byId("bugs").append(el("p", `${failures} reported test failures, errors or unexpected passes. See The work ahead for evidence.`, "deploy-detail"));
if (issues === null || issues === undefined) byId("bugs").append(el("p", "Open bug information unavailable. Check the project issue tracker.", "empty"));
else if (!issues.length) byId("bugs").append(el("p", "No open issues labelled Bug were reported. This does not establish that the product is defect-free.", "empty"));
else for (const issue of issues) {
  const row = el("div", undefined, "job");
  row.append(link(`#${issue.iid} · ${issue.title}`, issue.url));
  byId("bugs").append(row);
}

// A visual entry point into the same embedded report and existing detail views.
function revealTests(status, issue = "", event) {
  event?.preventDefault();
  byId("search").value = issue ? `#${issue}` : "";
  byId("status-filter").value = status;
  byId("component-filter").value = "all";
  renderTests();
  if (issue) {
    for (const group of byId("test-list").querySelectorAll(".issue-group")) {
      if (group.dataset.issue === issue) group.open = true;
    }
  }
  byId("work-heading").tabIndex = -1;
  if (window.location.hash !== "#blockers") window.history.pushState(null, "", "#blockers");
  byId("blockers").scrollIntoView();
  byId("work-heading").focus({ preventScroll: true });
}
for (const trigger of document.querySelectorAll("[data-test-filter]")) {
  trigger.addEventListener("click", (event) => revealTests(trigger.dataset.testFilter, "", event));
}
for (const trigger of document.querySelectorAll("[data-open-technical]")) {
  trigger.addEventListener("click", () => { byId("technical").querySelector("details").open = true; });
}
const chart = byId("result-chart");
const observedTotal = data.counts ? Object.values(data.counts).reduce((sum, count) => sum + count, 0) : 0;
const ring = el("div", undefined, "result-ring");
ring.setAttribute("aria-hidden", "true");
let angle = 0;
const stops = [];
for (const status of resultStatuses) {
  const count = data.counts?.[status] || 0;
  if (!count) continue;
  const end = angle + count / observedTotal * 360;
  stops.push(`var(--result-${status}) ${angle}deg ${end}deg`);
  angle = end;
}
if (stops.length) ring.style.background = `conic-gradient(${stops.join(",")})`;
const ringLabel = el("div", undefined, "ring-label");
ringLabel.append(el("strong", observedTotal ? observedTotal.toLocaleString() : "—"), el("span", "reported tests"));
chart.append(ring, ringLabel);
for (const status of resultStatuses) {
  const count = data.counts?.[status] || 0;
  if (!count) continue;
  const item = el("a", undefined, `legend-item ${status}`);
  item.href = "#blockers";
  item.append(el("span", labels[status]), el("strong", count.toLocaleString()), el("span", "↗", "legend-arrow"));
  item.addEventListener("click", (event) => revealTests(status, "", event));
  byId("result-legend").append(item);
}
if (!observedTotal) byId("result-legend").append(el("p", "No test results reported. Check report availability for the measurement scope.", "panel-note"));
byId("result-scope").textContent = `${missingReports.length ? `${missingReports.length} required reports unavailable. ` : ""}${unreliableReports.length ? `${unreliableReports.length} reports with runner problems. ` : ""}Observed test outcomes only. Test counts do not measure product completion.`;
for (const [count, title, status] of [[unexpected.length, "Unexpected outcomes", "unexpected"], [expected.length, "Expected failures", "xfailed"]]) {
  const item = el("a", undefined, `work-total ${status}`);
  item.href = "#blockers";
  item.append(el("strong", data.counts ? count.toLocaleString() : "—"), el("span", title));
  item.addEventListener("click", (event) => revealTests(status, "", event));
  byId("work-totals").append(item);
}
const pendingGroups = new Map();
for (const test of [...unexpected, ...expected]) {
  for (const iid of new Set(test.issues || [])) {
    const key = String(iid);
    if (!pendingGroups.has(key)) pendingGroups.set(key, []);
    pendingGroups.get(key).push(test);
  }
}
const orderedPending = [...pendingGroups.entries()].sort((a, b) => {
  const failures = (tests) => tests.filter((test) => ["failed", "error", "xpassed"].includes(test.status)).length;
  return failures(b[1]) - failures(a[1]) || Number(a[0]) - Number(b[0]);
});
for (const [iid, tests] of orderedPending.slice(0, 3)) {
  const issue = issueMetadata.get(iid);
  const row = el("a", undefined, "work-link");
  row.href = "#blockers";
  const text = el("span");
  text.append(el("strong", `#${iid} · ${issue?.title || "Issue title unavailable"}`));
  if (issue?.nextStep && issue.annotation?.state === "available") text.append(el("small", issue.nextStep));
  const counts = [...new Set(tests.map((test) => test.status))].map((status) => `${tests.filter((test) => test.status === status).length} ${labels[status].toLowerCase()}`);
  text.append(el("small", counts.join(" · ")));
  row.append(text, el("span", "↗"));
  row.addEventListener("click", (event) => revealTests("attention", iid, event));
  byId("work-preview").append(row);
}
const unlinkedPending = [...unexpected, ...expected].filter((test) => !test.issues?.length).length;
if (unlinkedPending || orderedPending.length > 3) {
  const more = el("a", `${orderedPending.length > 3 ? `${orderedPending.length - 3} more issues` : ""}${unlinkedPending ? `${orderedPending.length > 3 ? " · " : ""}${unlinkedPending} ${unlinkedPending === 1 ? "test" : "tests"} without an issue` : ""} ↗`, "more-work");
  more.href = "#blockers";
  more.addEventListener("click", (event) => revealTests("attention", "", event));
  byId("work-preview").append(more);
}
if (!pendingGroups.size && !unlinkedPending) byId("work-preview").append(el("p", observedTotal ? "No unexpected outcomes or expected failures in the reported tests." : "Pending work is unknown until test results are available.", "panel-note"));
for (const level of ["1", "2", "3", "4"]) {
  const item = el("a", undefined, "level-tile");
  item.href = "#technical";
  const tests = data.tests.filter((test) => String(test.level) === level);
  const sources = data.sources.filter((source) => source.included && String(source.level) === level);
  const inactive = level === "4";
  const notRequired = sources.length && sources.every((source) => source.state === "not_required");
  const available = sources.some((source) => source.state === "available");
  const partial = available && sources.some((source) => source.state !== "available");
  item.classList.add(inactive || notRequired || !available ? "level-unknown" : "level-observed");
  item.append(el("span", `L${level}`, "level-number"), el("strong", {1:"Unit / static",2:"Contracts / small integration",3:"Integration / replay",4:"Human acceptance"}[level]));
  item.append(el("small", inactive ? "Not activated in CI" : notRequired ? "Not required" : !available ? "No reports available" : `${tests.filter((test) => test.status === "passed").length}/${tests.length} passed${partial ? " · partial reports" : ""}${sources.some((source) => source.collectionErrors || (source.exitCode && ![1, 5].includes(source.exitCode))) ? " · runner problems" : ""}`));
  item.addEventListener("click", () => { byId("technical").querySelector("details").open = true; });
  byId("evidence-levels").append(item);
}
function matchesFeatureFilter(facts, filter) {
  if (filter === "pending") return facts.pending.length > 0;
  if (filter === "missing") return facts.missing.length > 0 || facts.total === 0;
  if (filter === "staging") return facts.staging.state !== "passed";
  return true;
}
function filterFeatures(filter) {
  let visible = 0;
  for (const { card, facts } of featureEntries) {
    card.hidden = !matchesFeatureFilter(facts, filter);
    if (!card.hidden) visible += 1;
  }
  for (const button of byId("feature-filters").querySelectorAll("button")) button.setAttribute("aria-pressed", String(button.dataset.filter === filter));
  byId("feature-filter-count").textContent = `${visible} of ${featureEntries.length} areas shown`;
  byId("feature-empty").hidden = visible > 0;
}
if (featureRegister?.state === "available" && featureEntries.length) {
  const features = featureRegister.items;
  const facts = featureEntries.map((entry) => entry.facts);
  const verified = facts.filter((fact) => fact.staging.state === "passed").length;
  const selectedPassed = facts.filter((fact) => fact.total > 0 && fact.passed === fact.total).length;
  const pending = facts.filter((fact) => fact.pending.length).length;
  for (const [count, title, note, className] of [[selectedPassed, "Selected checks pass", "Representative automated evidence", "checks"], [verified, "Recorded staging pass", "Bound to the observed staging version", "staging"], [pending, "Linked pending checks", "Areas with expected or unexpected outcomes", "pending"]]) {
    const item = el("div", undefined, `verification-stat ${className}`);
    const unknown = className === "pending" && !data.counts;
    item.append(el("strong", unknown ? "—" : `${count}/${features.length}`), el("span", title), el("small", unknown ? "No aggregate test results reported" : note));
    byId("verification-overview").append(item);
  }
  byId("feature-map-summary").textContent = `${features.length} feature ${features.length === 1 ? "area" : "areas"} · ${verified} with a recorded staging pass`;
  for (const [filter, label] of [["all", "All areas"], ["pending", "Linked pending"], ["missing", "Missing check evidence"], ["staging", "No staging pass"]]) {
    const button = el("button", undefined, "feature-filter");
    button.type = "button";
    button.dataset.filter = filter;
    button.setAttribute("aria-controls", "features");
    const unknown = filter === "pending" && !data.counts;
    const count = facts.filter((fact) => matchesFeatureFilter(fact, filter)).length;
    button.append(el("span", label), el("strong", unknown ? "—" : String(count)));
    button.disabled = unknown;
    if (unknown) button.title = "Linked pending checks are unknown until test results are available.";
    button.addEventListener("click", () => filterFeatures(filter));
    byId("feature-filters").append(button);
  }
  byId("show-all-features").addEventListener("click", () => {
    filterFeatures("all");
    byId("feature-filters").querySelector("button").focus();
  });
  byId("feature-toolbar").hidden = false;
  filterFeatures("all");
} else {
  const emptyRegister = featureRegister?.state === "available";
  byId("verification-overview").append(el("p", emptyRegister ? "No feature areas are registered in this report." : "Feature evidence is unavailable in this report.", "empty"));
  if (emptyRegister) byId("feature-map-summary").textContent = "No registered feature areas";
}

const forecastZone = "Europe/Stockholm";
const forecastDate = (value) => value ? new Intl.DateTimeFormat("en-GB", {
  timeZone: forecastZone, day: "numeric", month: "short", year: "numeric",
  hour: "2-digit", minute: "2-digit", timeZoneName: "short",
}).format(new Date(value)) : "Unavailable";
const forecastDay = (value) => new Intl.DateTimeFormat("en-GB", {
  timeZone: forecastZone, day: "numeric", month: "short", year: "numeric",
}).format(new Date(value));
const forecastDeadlineDay = (progress) => forecastDay(Date.parse(progress.deadlineAt) - 1);

function progressChart(progress, capacity = false) {
  const deadlineDay = forecastDeadlineDay(progress);
  const id = capacity ? "capacity-chart" : "progress-chart";
  const figure = el("figure", undefined, `progress-chart${capacity ? " capacity-chart" : ""}`);
  figure.append(el("figcaption", capacity ? `Capacity at the current pace · to ${deadlineDay}` : `From completed work to ${deadlineDay} · ${forecastZone}`, "chart-title"));
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 640 270");
  svg.setAttribute("role", "img");
  svg.setAttribute("tabindex", "0");
  svg.setAttribute("aria-labelledby", `${id}-title ${id}-description`);
  svg.setAttribute("aria-keyshortcuts", "ArrowLeft ArrowRight Home End Escape");
  const node = (tag, attributes, text) => {
    const item = document.createElementNS(svg.namespaceURI, tag);
    for (const [key, value] of Object.entries(attributes)) item.setAttribute(key, value);
    if (text !== undefined) item.textContent = text;
    svg.append(item);
    return item;
  };
  const instructions = "Hover or tap to inspect a date and value. Focus the chart and use arrow keys, Home or End; Escape closes the value.";
  node("title", { id: `${id}-title` }, capacity ? `Uncapped capacity forecast to ${deadlineDay}` : `Historical completions and forecast to ${deadlineDay}`);
  node("desc", { id: `${id}-description` }, capacity
    ? `${progress.capacityCompletions} additional W-T IDs from the published snapshot to the deadline, at ${progress.weeklyRate} per seven days. This scenario is not limited to the ${progress.remaining} currently pending tests and assumes enough comparable work is available. Dates use ${forecastZone}. ${instructions}`
    : `Solid line: completed W-T IDs deduplicated once across the entire displayed history interval. The two seven-day cards deduplicate each window separately, so a reopened and recompleted ID can count in both weekly windows but once in this line. Dashed line: ${progress.projectedCompletions ?? "unknown"} additional completions from ${progress.remaining} pending tests at the published snapshot. Dates use ${forecastZone}. ${progress.assumption} ${instructions}`);
  const actual = capacity ? [{ at: progress.asOf, completed: 0 }] : progress.chart.historical;
  const projected = capacity ? progress.chart.capacity : progress.chart.forecast;
  const from = Date.parse(actual[0].at);
  const until = Math.max(Date.parse(progress.asOf), Date.parse(progress.deadlineAt));
  const maximum = Math.max(1, ...[...actual, ...projected].map((point) => point.completed));
  const x = (at) => 46 + ((typeof at === "number" ? at : Date.parse(at)) - from) / Math.max(1, until - from) * 558;
  const y = (value) => 216 - value / maximum * 174;
  const ticks = [...new Set([0, Math.round(maximum / 2), maximum])];
  for (const value of ticks) {
    node("line", { x1: 46, x2: 604, y1: y(value), y2: y(value), class: "forecast-grid" });
    node("text", { x: 34, y: y(value) + 5, "text-anchor": "end" }, String(value));
  }
  node("text", { x: 46, y: 14 }, capacity ? "Additional W-T IDs" : "Cumulative W-T IDs");
  const path = (points, stepped) => points.map((point, index) => `${index ? stepped ? "H" : "L" : "M"}${x(point.at)} ${index && stepped ? `V${y(point.completed)}` : y(point.completed)}`).join(" ");
  if (!capacity) node("path", { d: path(actual, true), class: "forecast-actual", fill: "none" });
  if (projected.length) node("path", { d: path(projected, false), class: capacity ? "forecast-capacity" : "forecast-projection", fill: "none" });
  if (!capacity) {
    node("line", { x1: x(progress.asOf), x2: x(progress.asOf), y1: 42, y2: 216, class: "forecast-today" });
    node("text", { x: x(progress.asOf), y: 34, "text-anchor": "middle" }, "Snapshot");
  }
  node("text", { x: 46, y: 245 }, forecastDay(actual[0].at));
  node("text", { x: 604, y: 245, "text-anchor": "end" }, progress.deadlinePassed ? forecastDay(progress.asOf) : deadlineDay);
  const cursor = node("line", { x1: 46, x2: 46, y1: 42, y2: 216, class: "forecast-cursor", visibility: "hidden", "pointer-events": "none" });
  const tooltip = el("output", undefined, "chart-tooltip");
  tooltip.hidden = true;
  tooltip.id = `${id}-value`;
  tooltip.setAttribute("aria-live", "off");
  svg.setAttribute("aria-describedby", tooltip.id);
  figure.append(svg, tooltip);
  let selected = from;
  function interpolated(points, at) {
    const first = points[0];
    const last = points.at(-1);
    if (at <= Date.parse(first.at)) return first.completed;
    if (at >= Date.parse(last.at)) return last.completed;
    const right = points.findIndex((point) => Date.parse(point.at) >= at);
    const left = points[right - 1];
    const end = points[right];
    const fraction = (at - Date.parse(left.at)) / (Date.parse(end.at) - Date.parse(left.at));
    return Math.floor(left.completed + fraction * (end.completed - left.completed));
  }
  function inspect(at, keyboard = false) {
    selected = Math.max(from, Math.min(until, at));
    const isFuture = selected >= Date.parse(progress.asOf) && projected.length;
    const historical = actual.findLast((point) => Date.parse(point.at) <= selected)?.completed ?? 0;
    const value = isFuture ? interpolated(projected, selected) : historical;
    const baseline = actual.at(-1).completed;
    tooltip.setAttribute("aria-live", keyboard ? "polite" : "off");
    tooltip.replaceChildren(el("strong", selected === Date.parse(progress.deadlineAt) ? `End of ${deadlineDay} · ${forecastZone}` : forecastDate(new Date(selected).toISOString())), el("span", capacity
      ? `Capacity: ${value} additional W-T IDs`
      : isFuture ? `Forecast: ${value} cumulative W-T IDs (+${value - baseline} additional)` : `Historical: ${value} completed W-T IDs`));
    tooltip.hidden = false;
    cursor.setAttribute("x1", x(selected));
    cursor.setAttribute("x2", x(selected));
    cursor.setAttribute("visibility", "visible");
    const svgPoint = svg.createSVGPoint();
    svgPoint.x = x(selected);
    svgPoint.y = 42;
    const screenPoint = svgPoint.matrixTransform(svg.getScreenCTM());
    const bounds = figure.getBoundingClientRect();
    const left = Math.max(8, Math.min(figure.clientWidth - tooltip.offsetWidth - 8, screenPoint.x - bounds.left + 12));
    tooltip.style.left = `${left}px`;
    tooltip.style.top = `${screenPoint.y - bounds.top + 12}px`;
  }
  const hide = () => {
    tooltip.hidden = true;
    cursor.setAttribute("visibility", "hidden");
  };
  function inspectPointer(event) {
    const point = svg.createSVGPoint();
    point.x = event.clientX;
    point.y = event.clientY;
    const local = point.matrixTransform(svg.getScreenCTM().inverse());
    inspect(from + Math.max(0, Math.min(1, (local.x - 46) / 558)) * (until - from));
  }
  svg.addEventListener("pointermove", inspectPointer);
  svg.addEventListener("pointerdown", inspectPointer);
  svg.addEventListener("pointerleave", (event) => { if (event.pointerType !== "touch") hide(); });
  svg.addEventListener("focus", () => { if (tooltip.hidden) inspect(Math.max(from, Date.parse(progress.asOf)), true); });
  svg.addEventListener("blur", hide);
  svg.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { hide(); return; }
    const at = event.key === "Home" ? from : event.key === "End" ? until
      : event.key === "ArrowLeft" ? selected - 86400000 : event.key === "ArrowRight" ? selected + 86400000 : null;
    if (at !== null) { event.preventDefault(); inspect(at, true); }
  });
  const legend = el("div", undefined, "forecast-legend");
  if (capacity) legend.append(el("span", "Continued pace · uncapped capacity", "capacity-key"));
  else legend.append(el("span", "Historical completions", "actual-key"), el("span", "Forecast · fixed scope", "projection-key"));
  figure.append(legend, el("p", capacity
    ? `${progress.capacityCompletions} additional tests at ${progress.weeklyRate} W-T IDs per seven days. ${progress.daysRemaining.toFixed(1)} days remain at this snapshot; the calculation uses exact elapsed time and rounds down. This scenario assumes enough comparable work is available through the deadline. It is separate from today's ${progress.remaining} pending tests.`
    : "The historical line deduplicates W-T IDs over its whole displayed interval. Weekly cards deduplicate separately in each seven-day window; an ID completed in both windows may appear twice across cards. New tests introduced complete are excluded. The projection adds work from the published pending scope.", "footnote"), el("p", instructions, "chart-help"));
  return figure;
}

function requirementChart(progress) {
  const model = progress.requirements;
  const { historical: actual, forecast: projected } = model.chart;
  if (!actual.length) return el("p", "Pinned requirement history is unavailable.", "notice");
  const figure = el("figure", undefined, "progress-chart requirement-chart");
  figure.append(el("figcaption", "Requirements · history and forecast scenarios", "chart-title"));
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 640 270");
  svg.setAttribute("role", "img");
  svg.setAttribute("tabindex", "0");
  svg.setAttribute("aria-labelledby", "requirement-chart-title requirement-chart-description");
  svg.setAttribute("aria-keyshortcuts", "ArrowLeft ArrowRight Home End Escape");
  const node = (tag, attributes, value) => {
    const item = document.createElementNS(svg.namespaceURI, tag);
    for (const [key, entry] of Object.entries(attributes)) item.setAttribute(key, entry);
    if (value !== undefined) item.textContent = value;
    svg.append(item);
    return item;
  };
  node("title", { id: "requirement-chart-title" }, `Requirements forecast to ${forecastDeadlineDay(progress)}`);
  const asOf = Date.parse(progress.asOf);
  const deadline = Date.parse(progress.deadlineAt);
  const unlimitedAdditional = model.typicalCapacity?.atMean;
  const showUnlimited = asOf < deadline && Number.isFinite(unlimitedAdditional);
  const unlimitedTotal = showUnlimited ? model.currentTestComplete + unlimitedAdditional : 0;
  const capacityDescription = showUnlimited ? " The blue dashed line shows unlimited scope at the current pace." : "";
  node("desc", { id: "requirement-chart-description" }, `Solid steps show requirements with all directly linked report tests passing. Green dashed steps show the known-test scenario.${capacityDescription} Hover or tap; keyboard: arrows, Home, End, Escape. Dates use ${forecastZone}.`);
  const from = Date.parse(actual[0].at);
  const until = Math.max(from + 1, asOf, deadline);
  const top = Math.max(1, model.activeCount, unlimitedTotal, ...actual.map((point) => point.completed), ...projected.map((point) => point.completed));
  const x = (at) => 46 + ((typeof at === "number" ? at : Date.parse(at)) - from) / (until - from) * 558;
  const y = (count) => 216 - count / top * 174;
  for (const count of [...new Set([0, Math.round(top / 2), top])]) {
    node("line", { x1: 46, x2: 604, y1: y(count), y2: y(count), class: "forecast-grid" });
    node("text", { x: 34, y: y(count) + 5, "text-anchor": "end" }, String(count));
  }
  node("text", { x: 46, y: 14 }, "Requirements · direct tests complete");
  const step = (points) => points.map((point, index) => `${index ? "H" : "M"}${x(point.at)} ${index ? `V${y(point.completed)}` : y(point.completed)}`).join(" ");
  node("path", { d: step(actual), class: "forecast-actual", fill: "none" });
  if (projected.length) node("path", { d: step(projected), class: "forecast-projection", fill: "none" });
  if (showUnlimited) {
    node("path", { d: `M${x(asOf)} ${y(model.currentTestComplete)} L${x(deadline)} ${y(unlimitedTotal)}`, class: "forecast-capacity" });
  }
  node("line", { x1: x(asOf), x2: x(asOf), y1: 42, y2: 216, class: "forecast-today" });
  node("text", { x: 46, y: 245 }, forecastDay(actual[0].at));
  node("text", { x: 604, y: 245, "text-anchor": "end" }, forecastDeadlineDay(progress));
  const cursor = node("line", { x1: 46, x2: 46, y1: 42, y2: 216, class: "forecast-cursor", visibility: "hidden" });
  const tooltip = el("output", undefined, "chart-tooltip");
  tooltip.id = "requirement-chart-value";
  tooltip.hidden = true;
  figure.append(svg, tooltip);
  let selected = asOf;
  function inspect(at, keyboard = false) {
    selected = Math.max(from, Math.min(until, at));
    const scenario = selected > asOf;
    const points = scenario && projected.length ? projected : actual;
    const count = points.findLast((point) => Date.parse(point.at) <= selected)?.completed ?? points[0].completed;
    const value = !scenario ? `Report-backed: ${count} test-complete requirements`
      : model.state === "insufficient_data" ? "Scenario unavailable: insufficient catalog history"
      : model.additionalByDeadline === 0 ? `Known-test scenario: ${count} test-complete requirements · no additional named completions`
      : `Known-test scenario: ${count} test-complete requirements`;
    tooltip.setAttribute("aria-live", keyboard ? "polite" : "off");
    const dateLabel = selected === deadline ? `End of ${forecastDeadlineDay(progress)} · ${forecastZone}` : forecastDate(new Date(selected).toISOString());
    tooltip.replaceChildren(el("strong", dateLabel), el("span", value));
    if (scenario && showUnlimited) {
      const fraction = Math.min(1, (selected - asOf) / (deadline - asOf));
      const additional = Math.floor(unlimitedAdditional * fraction);
      tooltip.append(el("span", `Unlimited scope: ${model.currentTestComplete + additional} total (+${additional} additional)`));
    }
    tooltip.hidden = false;
    cursor.setAttribute("x1", x(selected)); cursor.setAttribute("x2", x(selected)); cursor.setAttribute("visibility", "visible");
    const point = svg.createSVGPoint(); point.x = x(selected); point.y = 42;
    const screen = point.matrixTransform(svg.getScreenCTM());
    const bounds = figure.getBoundingClientRect();
    tooltip.style.left = `${Math.max(8, Math.min(figure.clientWidth - tooltip.offsetWidth - 8, screen.x - bounds.left + 12))}px`;
    tooltip.style.top = `${screen.y - bounds.top + 12}px`;
  }
  const hide = () => { tooltip.hidden = true; cursor.setAttribute("visibility", "hidden"); };
  window.addEventListener("resize", hide);
  function pointer(event) {
    const point = svg.createSVGPoint(); point.x = event.clientX; point.y = event.clientY;
    const local = point.matrixTransform(svg.getScreenCTM().inverse());
    inspect(from + Math.max(0, Math.min(1, (local.x - 46) / 558)) * (until - from));
  }
  svg.addEventListener("pointermove", pointer);
  svg.addEventListener("pointerdown", pointer);
  svg.addEventListener("pointerleave", (event) => { if (event.pointerType !== "touch") hide(); });
  svg.addEventListener("focus", () => { if (tooltip.hidden) inspect(selected, true); });
  svg.addEventListener("blur", hide);
  svg.addEventListener("keydown", (event) => {
    if (event.key === "Escape") { hide(); return; }
    const at = event.key === "Home" ? from : event.key === "End" ? until : event.key === "ArrowLeft" ? selected - 86400000 : event.key === "ArrowRight" ? selected + 86400000 : null;
    if (at !== null) { event.preventDefault(); inspect(at, true); }
  });
  const legend = el("div", undefined, "forecast-legend");
  legend.append(el("span", "Historical test-complete", "actual-key"), el("span", "Known-test scenario", "projection-key"));
  if (showUnlimited) legend.append(el("span", "Unlimited scope", "capacity-key"));
  const capacityHelp = showUnlimited ? " The blue line assumes a steady pace and enough comparable work. Its readout rounds down to whole requirements." : "";
  figure.append(legend, el("p", `Historical counts can change when tests or their links change. The green steps cover known direct-test plans.${capacityHelp}`, "chart-help"));
  return figure;
}

function renderRequirements(progress, target) {
  const model = progress.requirements;
  if (!model || !["available", "insufficient_data"].includes(model.state)) {
    target.append(el("p", model?.reason || "Pinned requirement descriptions are unavailable; no requirement forecast was inferred.", "notice"));
    return;
  }
  const cards = el("div", undefined, "forecast-cards requirement-cards");
  for (const [title, value, note] of [
    ["Test-complete now", model.currentTestComplete, `Of ${model.activeCount} described requirements`],
    ["Additional by deadline", model.additionalByDeadline, "Known direct-test plans · scenario"],
    ["Total by deadline", model.totalByDeadline, "Current plus scenario · described scope"],
    ["Remaining at deadline", model.remainingAtDeadline, `Includes ${model.noDirectTests} without direct tests`],
  ]) {
    const card = el("article");
    card.append(el("h3", title), el("strong", value === null ? "—" : String(value), "forecast-value"), el("p", note));
    cards.append(card);
  }
  const typical = model.typicalCapacity ?? {};
  const capacity = el("article", undefined, "requirement-capacity");
  capacity.id = "unlimited-scope";
  const capacityMetric = el("div");
  capacityMetric.append(
    el("h3", "Unlimited scope · additional by deadline"),
    el("strong", typical.atMean == null ? "—" : String(typical.atMean), "forecast-value"),
  );
  const capacityContext = el("div");
  capacityContext.append(el("p", "Additional requirements with tests complete", "chart-title"));
  capacityContext.append(el("p", typical.atMean == null
    ? "Estimate unavailable. This needs seven days of requirement-linked test history and a sample of test-complete requirements."
    : `At the current pace, ${model.testCapacity} tests could be completed by ${forecastDeadlineDay(progress)}, averaging ${model.typicalTests.mean} weighted tests per requirement. This assumes enough comparable work is available.`));
  capacity.append(capacityMetric, capacityContext);
  target.append(capacity, cards, el("p", model.scope, "notice"));
  target.append(el("p", `${model.catalogCount} requirements have GitLab-numbered descriptions in the pinned notebook. ${model.uncatalogued.length} further IDs appear in report links (${model.uncataloguedTestCount} unique tests); their status is outside these cards. ${model.uncertainPlans} described requirements have uncertain test plans, and ${model.noDirectTests} have no direct tests. Formal acceptance remains unverified.`, "footnote"));
  if (model.state === "insufficient_data") target.append(el("p", "Insufficient catalog history for a seven-day pace; deadline values are unknown.", "notice"));
  target.append(requirementChart(progress));
  const sample = model.typicalTests;
  const sizing = el("details", undefined, "requirement-sizing");
  sizing.append(el("summary", "Sizing and forecast assumptions"));
  sizing.append(el("p", `Latest seven-day direct-linked rate: ${model.weeklyLinkedTestRate ?? "unknown"} unique W-T IDs; capacity through ${forecastDeadlineDay(progress)}: ${model.testCapacity ?? "unknown"} tests. Test-complete sample: ${sample.sampleSize} requirements; weighted tests mean ${sample.mean ?? "unknown"}, median ${sample.median ?? "unknown"}, range ${sample.minimum ?? "unknown"}–${sample.maximum ?? "unknown"}. Shared tests split for the sample and consume capacity once in the named scenario.`, "footnote"));
  sizing.append(el("p", `The unlimited-scope forecast divides test capacity by the sample mean and rounds down. Using the median gives ${typical.atMedian ?? "unknown"} additional requirements. The largest and smallest observed workloads give a range of ${typical.rangeLow ?? "unknown"}–${typical.rangeHigh ?? "unknown"}.`, "footnote"));
  sizing.append(el("p", `Model ${model.modelVersion}. ${model.assumptions}`, "footnote"));
  target.append(sizing);
  const trace = el("details", undefined, "requirement-trace");
  trace.append(el("summary", `Trace ${model.requirements.length} described requirements and ${model.uncatalogued.length} unmatched IDs`));
  const tests = new Map(progress.tests.map((test) => [test.id, test]));
  const projected = new Set(model.projected.map((item) => item.id));
  for (const requirement of model.requirements) {
    const item = el("details");
    const label = requirement.state === "test_complete" ? "Test-complete" : requirement.state === "no_direct_tests" ? "No direct tests" : "Incomplete";
    item.append(el("summary", `${requirement.id} · ${requirement.title} · ${label}${projected.has(requirement.id) ? " · scenario" : ""}`));
    item.append(el("p", `Acceptance unverified. Direct tests ${requirement.directTests.length}; supporting tests ${requirement.supportingTests.length}; pending or removed ${requirement.pendingTests.length}. ${requirement.planState === "uncertain" ? "Test plan uncertain." : "Current direct-test plan."}`, "footnote"));
    item.append(link("Pinned notebook description ↗", requirement.url));
    const list = el("ul", undefined, "forecast-tests");
    for (const testId of requirement.directTests) {
      const test = tests.get(testId);
      const detached = requirement.detachedTests?.includes(testId);
      const association = detached ? test ? test.links?.some((item) => item.id === requirement.id && item.kind === "supporting") ? "Now supporting only" : "Direct link removed" : "Removed from current report" : test?.name;
      const row = el("li");
      row.append(el("strong", testId), el("span", association), el("span", detached ? `${test?.status || "missing"} · not directly linked` : test?.status || "removed", "forecast-status"));
      if (test) row.append(link("Report row ↗", progress.sources.at(-1)?.reportUrl ? `${progress.sources.at(-1).reportUrl}#L${test.line}` : null));
      list.append(row);
    }
    item.append(list);
    if (requirement.supportingTests.length) item.append(el("p", `Supporting only: ${requirement.supportingTests.join(", ")}. These do not establish test-complete status.`, "footnote"));
    trace.append(item);
  }
  const unmatched = el("details");
  unmatched.append(el("summary", `Report IDs without notebook descriptions (${model.uncatalogued.length})`), el("p", model.uncatalogued.map((item) => `${item.id} (${item.testCount})`).join(" · "), "footnote"));
  trace.append(unmatched);
  target.append(trace);
}

function renderProgress() {
  const target = byId("progress");
  const progress = data.progress;
  if (!progress || !["available", "insufficient_history"].includes(progress.state)) {
    target.append(el("p", progress?.reason || "Main report history is unavailable. No forecast was inferred.", "empty"));
    return;
  }
  const deadlineDay = forecastDeadlineDay(progress);
  byId("progress-deadline-caption").textContent = `Requirements forecast / ${deadlineDay} · ${forecastZone}`;
  const context = el("div", undefined, "forecast-context");
  context.append(el("span", `Calculated ${forecastDate(progress.asOf)} · main`), repositoryLink(progress.commit.slice(0, 8), "docs/test-report/01-test-report.md", progress.commit));
  target.append(context);
  renderRequirements(progress, target);
  const testDetails = el("details", undefined, "test-calculation");
  testDetails.append(el("summary", "Test throughput and calculation evidence"));
  const cards = el("div", undefined, "forecast-cards");
  const change = progress.weeklyChange;
  const comparison = change === null ? "Previous period: insufficient history" : `${change > 0 ? "+" : ""}${change} vs previous 7 days (${progress.previousWeeklyRate})`;
  const entries = [
    ["Test-based throughput", progress.weeklyRate, `W-T IDs / last 7 days · ${comparison}`],
    [`Forecast to ${deadlineDay}`, progress.projectedCompletions, "Additional tests · capped at published pending work"],
    ["Remaining at deadline", progress.remainingAtDeadline, `Of ${progress.remaining} pending W-T IDs in the report`],
    ["Capacity at current pace", progress.capacityCompletions ?? null, `Additional tests by ${deadlineDay} · without the pending-scope cap`],
  ];
  for (const [title, value, note] of entries) {
    const card = el("article");
    card.append(el("h3", title), el("strong", value === null ? "—" : String(value), "forecast-value"), el("p", note));
    cards.append(card);
  }
  testDetails.append(cards);
  testDetails.append(el("p", `Latest seven days: (${forecastDate(progress.periodStart)}, ${forecastDate(progress.asOf)}] · ${progress.weeklyRate ?? "unknown"} unique completions. Previous seven days: (${forecastDate(progress.previousPeriodStart)}, ${forecastDate(progress.periodStart)}] · ${progress.previousWeeklyRate ?? "unknown"} unique completions. Left endpoint excluded; right endpoint included in each window.`, "footnote"));
  if (progress.state === "insufficient_history") testDetails.append(el("p", "Insufficient history · otillräckligt underlag. At least seven days of main report history are required.", "notice"));
  if (progress.deadlinePassed && progress.state === "available") testDetails.append(el("p", "The deadline has passed. Forecasted additional completions: 0.", "notice"));
  else if (progress.remaining === 0 && progress.state === "available") testDetails.append(el("p", "No pending W-T IDs in the published report. Scope-limited forecast: 0; no estimated finish date.", "notice"));
  else if (progress.weeklyRate === 0) testDetails.append(el("p", "No pending tests completed in the last seven days. Forecast: 0; no estimated finish date.", "notice"));
  else if (progress.estimatedFinish) testDetails.append(el("p", `Estimated finish at this pace: ${forecastDate(progress.estimatedFinish)}. This is a linear scenario, not a delivery commitment.`, "footnote"));
  testDetails.append(el("p", `Test-based throughput (testbaserad arbetstakt). Scope-limited forecast: ${progress.assumption} Capacity at the current pace assumes enough comparable work is available. Tests and requirements do not have a one-to-one relationship. Deadline includes ${deadlineDay} in ${forecastZone}.`, "footnote"));
  testDetails.append(progressChart(progress));
  if (progress.chart.capacity?.length) testDetails.append(progressChart(progress, true));
  const trace = el("div", undefined, "forecast-trace");
  trace.append(el("h3", "Trace the calculation"), el("p", `History starts ${forecastDate(progress.historyStart)}. Reopened tests that are waiting again are included in pending scope.`, "footnote"));
  const groups = [
    ["Completed in the last 7 days", progress.groups.recent],
    ["Completed in the previous 7 days", progress.groups.previous],
    ["New tests introduced complete · excluded from throughput", progress.groups.newCompleted],
    ["Reopenings in the last 7 days", progress.groups.reopened],
    ["Removals in the last 7 days · excluded from completions", progress.groups.removed],
    ["Restored tests · excluded from completions", progress.groups.restored || []],
    ["Today's pending W-T IDs", progress.remainingTests.map((test) => ({ ...test, source: progress.sources.length - 1 }))],
  ];
  for (const [title, tests] of groups) {
    const details = el("details");
    details.append(el("summary", `${title} (${tests.length})`));
    const list = el("ul", undefined, "forecast-tests");
    for (const test of tests) {
      const item = el("li");
      const source = progress.sources[test.source];
      const rowSource = progress.sources[test.rowSource ?? test.source];
      const name = test.reportedId ? `${test.name} · originally reported as ${test.reportedId}` : test.name;
      item.append(el("strong", test.id), el("span", name), el("span", `${test.from || "—"} → ${test.to || test.status || "removed"}`, "forecast-status"));
      if (source) {
        item.append(el("span", forecastDate(source.at)), link(`Commit ${source.commit.slice(0, 8)} ↗`, source.commitUrl), link(test.kind === "removed" ? "Previous report row ↗" : "Report row ↗", rowSource?.reportUrl ? `${rowSource.reportUrl}#L${test.line}` : null));
        const ci = source.ci;
        if (ci?.state === "available") item.append(link(`CI #${ci.id} · ${ci.status} ↗`, ci.url), el("small", ci.scope));
        else item.append(el("small", "CI evidence unavailable; completion is declared by the versioned test report."));
      }
      list.append(item);
    }
    details.append(tests.length ? list : el("p", "No matching changes in this period.", "footnote"));
    trace.append(details);
  }
  testDetails.append(trace);
  target.append(testDetails);
}
renderProgress();
