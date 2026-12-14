import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import Admin from "../../../../src/frontend/src/pages/Admin.jsx";
import rules from "../../../data/mocks_data/ui/admin-rules.json";
import bagHandover from "../../../data/mocks_data/ui/bag-handover.json";
import data from "../../../data/mocks_data/ui/enabled-rules.json";
import { mockFetch } from "../network.js";

const saved = { ...rules.saved, tailgating: data.tailgating, man_down: data.man_down, bag_handover: bagHandover.saved };
const types = [
  ["wrong_direction", "Wrong way"],
  ["forbidden_zone", "Forbidden zone"],
  ["long_dwell", "Long dwell"],
  ["tailgating", "Tailgating"],
  ["man_down", "Man down"],
  ["bag_handover", "Bag handover"],
];
const camera = rules.camera_id;
const rulePath = (type, id = camera) => `/cameras/${id}/rules/${type}`;
const radio = (label) => screen.getByRole("radio", { name: new RegExp(`^${label}(, unsaved changes)?$`) });
const expectState = (label, description) => {
  expect(screen.queryByRole("radio", {
    name: new RegExp(`^${label}(, unsaved changes)?$`), description,
  })).not.toBeNull();
};

function showAdmin(respond) {
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  mockFetch((path, method, body) => {
    const answer = respond(path, method, body);
    if (answer !== undefined) return answer;
    if (path === "/health/cameras") return { body: [{ camera_id: camera }, { camera_id: camera + 1 }] };
    const type = path.split("/").at(-1);
    if (method === "GET" && Object.hasOwn(saved, type)) return { body: saved[type] };
    throw new Error(`Unexpected request: ${method} ${path}`);
  });
  render(<Admin loadSavedRule />);
}

function draftValue(type) {
  if (type === "wrong_direction" || type === "forbidden_zone") {
    return screen.getAllByRole("gridcell").map((cell) => cell.dataset.state);
  }
  return type === "long_dwell"
    ? ["Minutes", "Seconds"].map((name) => screen.getByRole("spinbutton", { name, exact: true }).value)
    : [
      screen.getByRole("checkbox", { name: "Enabled", exact: true }).checked,
      ...(type === "man_down" ? [screen.getByRole("spinbutton", { name: "Lying confirmation duration", exact: true }).value] : []),
    ];
}

function edit(type) {
  const fill = (name, value) => fireEvent.change(screen.getByRole("spinbutton", { name, exact: true }), { target: { value } });
  if (type === "wrong_direction" || type === "forbidden_zone") {
    if (type === "wrong_direction") fireEvent.click(screen.getByRole("radio", { name: "Clear", exact: true }));
    const mark = type === "wrong_direction" ? "A" : "forbidden";
    const cells = screen.getAllByRole("gridcell").filter((cell) => cell.dataset.state === mark);
    expect(cells.length).toBeGreaterThan(0);
    for (const cell of cells) fireEvent.click(within(cell).getByRole("button"));
  } else if (type === "long_dwell") {
    fill("Minutes", data.edit.minutes);
    fill("Seconds", data.edit.seconds);
  } else {
    fireEvent.click(screen.getByRole("checkbox", { name: "Enabled", exact: true }));
    if (type === "man_down") fill("Lying confirmation duration", data.edit.lying_confirmation_duration);
  }
}

test.each(types)("loading and missing rule remain distinct (%s) @issue-664 @issue-697", async (type, label) => {
  let release;
  const pending = new Promise((resolve) => { release = resolve; });
  showAdmin((path) => path === rulePath(type) ? pending : undefined);
  await screen.findByRole("radio", { name: label, exact: true });
  expectState(label, "Loading…");
  await act(async () => release({ status: 404, body: { error: "rule_not_found" } }));
  expectState(label, "Not configured");
});

test.each([false, true])("Man down defaults remain unsaved when enabled is %s @issue-664 @issue-697", async (enabled) => {
  showAdmin((path) => path === rulePath("man_down") ? { body: { ...data.man_down_defaults, enabled } } : undefined);
  await waitFor(() => expectState("Man down", "Default (not saved)"));
});

test.each([
  ["wrong_direction", "Wrong way", { source_cells: [] }, "Disabled"],
  ["forbidden_zone", "Forbidden zone", { forbidden_cells: [] }, "Disabled"],
  ["tailgating", "Tailgating", { enabled: false }, "Disabled"],
  ["tailgating", "Tailgating", { source_cells: [] }, "Enabled, no area"],
  ["tailgating", "Tailgating", data.incomplete_tailgating, "Not loaded"],
  ["long_dwell", "Long dwell", { max_seconds: 0 }, "Disabled"],
  ["man_down", "Man down", { enabled: false }, "Disabled"],
])("saved %s state from %j %j is %s @issue-664 @issue-697", async (type, label, patch, expected) => {
  showAdmin((path) => path === rulePath(type) ? {
    body: patch === data.incomplete_tailgating ? patch : { ...saved[type], ...patch },
  } : undefined);
  await waitFor(() => expectState(label, expected));
});

test.each(types.flatMap(([type, label]) => data.read_errors.map((failure, i) => [type, i, label, failure])))(
  "read_failures_are_not_disabled_or_missing (%s, %i) @issue-664 @issue-697",
  async (type, _index, label, failure) => {
    showAdmin((path) => path === rulePath(type) ? failure : undefined);
    await waitFor(() => expectState(label, "Not loaded"));
  },
);

test.each(types.flatMap(([type, label]) => data.write_errors.map((failure, i) => [type, i, label, failure])))(
  "failed_save_retains_backend_status_and_draft (%s, %i) @issue-664 @issue-697",
  async (type, _index, label, failure) => {
    const writes = [];
    showAdmin((path, method, body) => {
      if (method !== "PUT") return undefined;
      writes.push({ path, body });
      return failure;
    });
    await waitFor(() => expectState(label, "Enabled"));
    fireEvent.load(screen.getByRole("img", { name: `Camera ${camera} still` }));
    fireEvent.click(radio(label));
    const original = draftValue(type);
    edit(type);
    const edited = draftValue(type);
    expect(edited).not.toEqual(original);
    const panel = within(screen.getByRole("region", { name: "Rule editor" }));
    fireEvent.click(panel.getByRole("button", { name: "Save rule", exact: true }));
    await panel.findAllByText(/Rule not saved:|Configuration rejected\./);
    expect(writes).toHaveLength(1);
    expect(writes[0].path).toBe(rulePath(type));
    expectState(label, "Enabled");
    expect(panel.getByText(/^Unsaved changes\./)).toBeTruthy();
    expect(draftValue(type)).toEqual(edited);
  },
);

test.each(types)("a late read cannot replace the new camera's %s status @issue-664 @issue-697", async (type, label) => {
  let release;
  const old = new Promise((resolve) => { release = resolve; });
  showAdmin((path) => {
    if (path === rulePath(type)) return old;
    if (path === rulePath(type, camera + 1)) return { status: 404, body: { error: "rule_not_found" } };
  });
  const select = await screen.findByRole("combobox", { name: "Camera" });
  expectState(label, "Loading…");
  fireEvent.change(select, { target: { value: String(camera + 1) } });
  await waitFor(() => expectState(label, "Not configured"));
  await act(async () => release({ body: saved[type] }));
  expectState(label, "Not configured");
});

test("a completed save updates status without clearing a newer draft @issue-664 @issue-697", async () => {
  let release;
  const pending = new Promise((resolve) => { release = resolve; });
  showAdmin((path, method) => path === rulePath("man_down") && method === "PUT" ? pending : undefined);
  await waitFor(() => expectState("Man down", "Enabled"));
  fireEvent.click(radio("Man down"));
  edit("man_down");
  fireEvent.click(screen.getByRole("button", { name: "Save rule", exact: true }));
  expectState("Man down", "Enabled");
  const enabled = screen.getByRole("checkbox", { name: "Enabled", exact: true });
  fireEvent.click(enabled);
  await act(async () => release({ body: { ...saved.man_down, enabled: false } }));
  expectState("Man down", "Disabled");
  expect(enabled.checked).toBe(true);
  expect(screen.getByText(/^Unsaved changes\./)).toBeTruthy();
});
