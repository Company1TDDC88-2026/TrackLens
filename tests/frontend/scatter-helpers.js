import settings from "../data/mocks_data/ui/sudden-scatter-defaults.json" with { type: "json" };
import data from "../data/mocks_data/ui/sudden-scatter.json" with { type: "json" };

export { data };
export const type = "sudden_scatter";
export const label = "Sudden scatter";
export const defaults = Object.fromEntries(
  Object.entries(settings.settings).map(([key, value]) => [key, value.default]),
);
export const fields = Object.keys(defaults);
export const parameter = data.ui_parameters;
const parameters = Object.fromEntries(Object.entries(settings.settings).map(([name, value]) => [
  name, {
    default: value.default, ...parameter[name], ...value.allowed, editable: true,
    ...Object.fromEntries(Object.entries(value.recommended ?? {}).map(([key, bound]) => [`recommended_${key}`, bound])),
    ...(settings.integer_settings.includes(name) ? { integer: true } : {}),
  },
]));
const levels = Object.entries(settings.levels).map(([level, percentile]) => ({
  level, label: level.replaceAll("_", " ").replace(/^./, (char) => char.toUpperCase()), scatter_percentile: percentile,
}));

export function settingsResponse(camera, overrides = {}) {
  return {
    ...defaults, camera_id: camera, saved: overrides.version != null, version: null,
    parameters, levels, ...overrides,
  };
}
