import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { expect, test } from "vitest";
import StatisticsSettings from "../../../../src/frontend/src/pages/StatisticsSettings.jsx";
import metadata from "../../../data/mocks_data/ui/statistics-fr120.json";
import detectors from "../../../data/mocks_data/ui/statistics-detectors.json";
import baselineText from "../../../data/mocks_data/ui/baseline-text.json";
import warningCases from "../../../data/mocks_data/ui/baseline-warning.json";
import { mockFetch } from "../network.js";

const features = ["direction", "dwell"];
const other = (feature) => features.find((candidate) => candidate !== feature);
const cameraId = baselineText.camera_id;

// Admin holds Advanced settings' open state and the unsaved flag (#673)
function Settings({ detector }) {
  const [info, onInfo] = useState(null);
  const [advanced, setAdvanced] = useState(false);
  return (
    <StatisticsSettings
      cameraId={cameraId}
      detector={detector}
      advanced={advanced}
      setAdvanced={setAdvanced}
      info={info}
      onInfo={onInfo}
      onDirty={() => {}}
    />
  );
}

async function showStatistics(detector, statistics, baselines) {
  mockFetch((path) => {
    if (path === `/cameras/${cameraId}/statistics`) return { body: statistics };
    if (path === `/cameras/${cameraId}/baselines`) return { body: baselines };
    if (path.endsWith("/distribution")) return { status: 404, body: {} };
    throw new Error(`Unexpected request: ${path}`);
  });
  render(<Settings detector={detector} />);
  await screen.findByRole("button", { name: "Save settings", exact: true });
  await screen.findByRole("region", { name: "Baseline status", exact: true });
}

test.each(features)("46-121 %s fields use the API labels and help @issue-510", async (detector) => {
  await showStatistics(detector, metadata.get, baselineText.baselines);
  fireEvent.click(screen.getByRole("button", { name: "Advanced settings" }));
  for (const [key, { label, help }] of Object.entries(metadata.get.parameters)) {
    const fields = document.querySelectorAll(`input[name="${key}"]`);
    if (detectors.views[other(detector)].own.includes(key)) {
      expect(fields).toHaveLength(0);
      continue;
    }
    expect(fields).toHaveLength(1);
    expect(screen.getByLabelText(label, { selector: "input", exact: true })).toBe(fields[0]);
    expect(within(fields[0].parentElement).queryByText(key, { exact: true })).toBeNull();
    const name = `About ${label}`;
    const button = screen.getByRole("button", { name, exact: true });
    expect(button.getAttribute("aria-expanded")).toBe("false");
    expect(screen.queryByRole("region", { name, exact: true })).toBeNull();
    fireEvent.click(button);
    expect(screen.getByRole("region", { name, exact: true }).textContent).toContain(help);
    fireEvent.click(button);
    expect(screen.queryByRole("region", { name, exact: true })).toBeNull();
  }
});

const scenarios = [
  ["46-371", "both_below", 12, 30],
  ["46-372", "camera_1", 12, null],
  ["46-372", "dwell_equal", 12, null],
  ["46-372", "direction_above", null, 30],
  ["46-372", "camera_2", null, 10],
  ["46-374", "no_dwell_baseline", 12, 50],
  ["46-375", "dwell_off", 12, null],
];

test.each(scenarios.flatMap(([id, entry, direction, dwell]) => [
  [id, entry, "direction", direction], [id, entry, "dwell", dwell],
]))("%s %s in %s: warning needs %s tracks @issue-518", async (_id, entry, detector, needed) => {
  const scenario = warningCases[entry];
  const stats = { ...metadata.get, statistics: {
    ...metadata.get.statistics,
    n_min: scenario.n_min,
    direction_enabled: scenario.direction.enabled,
    dwell_enabled: scenario.dwell.enabled,
  } };
  const baselines = {
    ...baselineText.baselines,
    n_min: scenario.n_min,
    baselines: baselineText.baselines.baselines.flatMap((row) => {
      const { n, enabled } = scenario[row.feature];
      return n === null ? [] : [{ ...row, n, detector_enabled: enabled, active: n >= scenario.n_min }];
    }),
  };
  await showStatistics(detector, stats, baselines);
  const warning = screen.queryByRole("status");
  if (needed === null) expect(warning).toBeNull();
  else {
    const label = detector === "direction" ? "Statistical direction" : "Statistical Long dwell";
    expect(warning?.textContent).toBe(`${label} is not yet active for this camera: ${needed} more tracks needed.`);
  }
});

test.each(features)("46-512 %s shows its own build time and known period using the host zone @issue-674", async (feature) => {
  await showStatistics(feature, metadata.get, baselineText.baselines);
  const row = baselineText.baselines.baselines.find((item) => item.feature === feature);
  const text = within(screen.getByRole("region", { name: "Baseline status" })).getByRole("listitem").textContent;
  // This test suite's unit tests exercise explicit zones. Here the component's
  // source fields and omission of a partial period are under test.
  expect(text).toContain(baselineText.expected[feature].name);
  const format = new Intl.DateTimeFormat("en-GB", {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  });
  expect(text).toContain(format.format(new Date(row.built_at)));
  if (row.data_from) {
    expect(text).toContain(`from ${format.format(new Date(row.data_from))} to ${format.format(new Date(row.data_to))}`);
  } else {
    expect(text).not.toContain(format.format(new Date(row.data_to)));
  }
});
