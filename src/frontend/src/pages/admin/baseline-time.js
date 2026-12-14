// Use fixed en-US parts (e.g. Sep, not Sept) in the browser's time zone.
// An explicit zone also permits exercising date boundaries without a browser.
export function baselineTimeFormatter(timeZone) {
  const formatter = new Intl.DateTimeFormat("en-US", {
    timeZone, day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  });
  return (iso) => {
    const p = Object.fromEntries(formatter.formatToParts(new Date(iso)).map(({ type, value }) => [type, value]));
    return `${p.day} ${p.month} ${p.year}, ${p.hour}:${p.minute}`;
  };
}
