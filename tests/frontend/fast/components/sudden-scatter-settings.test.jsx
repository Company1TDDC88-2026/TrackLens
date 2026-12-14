import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterAll, beforeAll, expect, test, vi } from "vitest";
import Admin from "../../../../src/frontend/src/pages/Admin.jsx";
import rules from "../../../data/mocks_data/ui/admin-rules.json";
import { data, defaults, fields, label, parameter, settingsResponse, type } from "../../scatter-helpers.js";
import { mockFetch } from "../network.js";

// jsdom has no native modal API; browser tests cover the actual dialog.
const showModal = Object.getOwnPropertyDescriptor(HTMLDialogElement.prototype, "showModal");
beforeAll(() => Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
  configurable: true,
  value() { this.setAttribute("open", ""); },
}));
afterAll(() => {
  if (showModal) Object.defineProperty(HTMLDialogElement.prototype, "showModal", showModal);
  else delete HTMLDialogElement.prototype.showModal;
});

const url = `/cameras/1/rules/${type}`;

async function open({ reply, initial = settingsResponse(1, data.saved) } = {}) {
  const requests = [];
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  mockFetch((path, method, body) => {
    if (path === "/health/cameras") return { body: [{ camera_id: 1 }, { camera_id: 2 }] };
    if (path === url) {
      requests.push({ method, body });
      if (method === "GET") return { body: initial };
      if (method === "PUT" && reply) return reply;
    }
    if (/\/cameras\/\d+\/baselines$/.test(path)) return { body: { baselines: [] } };
    const rule = path.split("/").at(-1);
    if (method === "GET" && Object.hasOwn(rules.saved, rule)) return { body: rules.saved[rule] };
    if (method === "GET" && path.includes("/rules/")) return { status: 404, body: { error: "rule_not_found" } };
    throw new Error(`Unexpected request ${method} ${path}`);
  });
  render(<Admin loadSavedRule />);
  await screen.findByRole("heading", { name: "Wrong way configuration", exact: true });
  const scatter = screen.queryByRole("radio", { name: label, exact: true });
  expect(scatter, "#1143 Scatter Admin entry is absent").not.toBeNull();
  fireEvent.click(scatter);
  const region = within(screen.getByRole("region", { name: "Rule editor", exact: true }));
  await region.findByRole("checkbox", { name: parameter.enabled.label, exact: true });
  fireEvent.click(region.getByRole("button", { name: "Advanced settings", exact: true }));
  return { region, requests };
}

const input = (editor, name) => editor.getByRole("spinbutton", { name: parameter[name].label, exact: true });
const change = (element, value) => fireEvent.change(element, { target: { value: String(value) } });
const save = (editor) => {
  fireEvent.click(editor.getByRole("button", { name: "Save settings", exact: true }));
  const dialog = screen.queryByRole("alertdialog");
  if (dialog) fireEvent.click(within(dialog).getByRole("button", { name: "Save settings", exact: true }));
};
const select = (editor, name) => editor.getByRole("radio", { name: new RegExp(`^${name}\\b`) });

test.each([false, true])("48-CT4-62 test_48_ct4_62_editor_renders_saved_or_default_api_metadata (saved=%s) @issue-1143", async (saved) => {
  const initial = settingsResponse(1, saved ? data.saved : {});
  const { region, requests } = await open({ initial });
  const enabled = region.getByRole("checkbox", { name: parameter.enabled.label, exact: true });
  expect(enabled.checked).toBe(initial.enabled);
  for (const key of ["r_origin", "t_window", "speed_floor", "n_min_scatter", "n_min_baseline", "learning_window_days", "scatter_percentile"]) {
    expect(Number(input(region, key).value)).toBe(initial[key]);
  }
  const timezone = region.getByLabelText(parameter.timezone.label, { exact: true });
  expect(timezone.value).toBe(initial.timezone);
  expect(region.queryByLabelText(/t_sync|synchroni[sz]ation/i)).toBeNull();
  fireEvent.click(region.getByRole("button", { name: `About ${parameter.speed_floor.label}`, exact: true }));
  expect(region.getByText(parameter.speed_floor.help, { exact: true })).toBeTruthy();
  expect(region.getAllByText(/body heights\s*\/\s*s|body heights per second/i).length).toBeGreaterThan(0);
  expect(select(region, "Rare").checked).toBe(true);
  expect(requests.filter(({ method }) => method === "PUT")).toEqual([]);
});

test("48-CT4-63 test_48_ct4_63_disabled_save_uses_full_payload_and_response @issue-1143", async () => {
  const canonical = settingsResponse(1, {
    ...data.save, ...data.canonical, enabled: false, sensitivity_level: "custom",
  });
  const { region, requests } = await open({ reply: { body: canonical } });
  fireEvent.click(select(region, "Very rare"));
  expect(Number(input(region, "scatter_percentile").value)).toBe(0.995);
  fireEvent.click(select(region, "Extremely rare"));
  expect(Number(input(region, "scatter_percentile").value)).toBe(0.999);
  fireEvent.click(select(region, "Custom"));
  change(input(region, "scatter_percentile"), data.save.scatter_percentile);
  expect(select(region, "Custom").checked).toBe(true);
  change(input(region, "r_origin"), data.save.r_origin);
  fireEvent.click(region.getByRole("checkbox", { name: parameter.enabled.label, exact: true }));
  save(region);
  await waitFor(() => expect(requests.filter(({ method }) => method === "PUT")).toHaveLength(1));
  const submitted = requests.find(({ method }) => method === "PUT").body;
  expect(Object.keys(submitted).sort()).toEqual([...fields, "version"].sort());
  expect(submitted).toEqual({
    ...defaults, speed_floor: data.saved.speed_floor, ...data.save,
    enabled: false, sensitivity_level: "custom", version: data.saved.version,
  });
  await waitFor(() => expect(Number(input(region, "r_origin").value)).toBe(data.canonical.r_origin));
  expect(Number(input(region, "scatter_percentile").value)).toBe(data.canonical.scatter_percentile);
  change(input(region, "r_origin"), data.save.r_origin);
  save(region);
  await waitFor(() => expect(requests.filter(({ method }) => method === "PUT")).toHaveLength(2));
  expect(requests.at(-1).body.version).toBe(data.canonical.version);
});

test.each([
  [422, data.invalid, /Speed increase must be at least 0/],
  [409, data.conflict, /settings changed|reload saved settings|conflict/i],
])("48-CT4-64 test_48_ct4_64_failed_save_keeps_draft (%s) @issue-1143", async (status, body, message) => {
  const { region, requests } = await open({ reply: { status, body } });
  change(input(region, "speed_floor"), 0.35);
  save(region);
  await waitFor(() => expect(requests.filter(({ method }) => method === "PUT")).toHaveLength(1));
  expect(await region.findAllByText(message)).not.toHaveLength(0);
  expect(Number(input(region, "speed_floor").value)).toBe(0.35);
  expect(region.getAllByText(/Unsaved changes|Reload saved settings/i)).not.toHaveLength(0);
  expect(requests.find(({ method }) => method === "PUT").body.version).toBe(data.saved.version);
});
