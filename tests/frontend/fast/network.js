import { vi } from "vitest";

// Intercept only fetch, so production URLs, error decoding and state updates run.
export function mockFetch(respond) {
  const requests = vi.fn(async (url, options = {}) => {
    const { pathname, search } = new URL(url);
    const { method = "GET", body } = options;
    const response = await respond(pathname, method, body === undefined ? undefined : JSON.parse(body), search);
    if (response === "offline") throw new TypeError("Failed to fetch");
    const { status = 200, body: payload } = response;
    return status === 204 ? new Response(null, { status }) : Response.json(payload, { status });
  });
  vi.stubGlobal("fetch", requests);
  return requests;
}
