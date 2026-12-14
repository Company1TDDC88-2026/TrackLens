// @vitest-environment node
import { execFileSync } from "node:child_process";
import { expect, test } from "vitest";
import { baselineTimeFormatter } from "../../../../src/frontend/src/pages/admin/baseline-time.js";
import baselineText from "../../../data/mocks_data/ui/baseline-text.json";
import cases from "../../../data/mocks_data/ui/baseline-time-zones.json";

test.each(cases)("46-512 $zone displays $iso as $text @issue-674", ({ zone, iso, text }) => {
  expect(baselineTimeFormatter(zone)(iso)).toBe(text);
});

test.each(baselineText.locales)("46-512 fixed format under host locale %s @issue-674", (locale) => {
  const inputs = baselineText.baselines.baselines.flatMap((row) =>
    [row.built_at, ...(row.data_from && row.data_to ? [row.data_from, row.data_to] : [])],
  );
  const expected = Object.values(baselineText.expected).flatMap(({ built, period }) => [built, ...(period ?? [])]);
  const module = new URL("../../../../src/frontend/src/pages/admin/baseline-time.js", import.meta.url);
  const output = execFileSync(process.execPath, ["--input-type=module", "-e", `
    import { baselineTimeFormatter } from ${JSON.stringify(module.href)};
    process.stdout.write(JSON.stringify({
      locale: new Intl.DateTimeFormat().resolvedOptions().locale,
      times: ${JSON.stringify(inputs)}.map(baselineTimeFormatter()),
    }));
  `], {
    encoding: "utf8",
    env: { ...process.env, LC_ALL: `${locale.replace("-", "_")}.UTF-8`, TZ: baselineText.timezone },
  });
  const result = JSON.parse(output);
  expect(result.locale).toBe(locale);
  expect(result.times).toEqual(expected);
});
