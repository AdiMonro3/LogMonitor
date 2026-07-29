import { describe, it, expect, beforeEach, vi, afterEach } from "vitest";
import { api, setApiKey, getApiKey, ApiError } from "./api.js";

function mockFetch(status, payload) {
  return vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    text: async () => (payload === undefined ? "" : JSON.stringify(payload)),
  });
}

describe("api client", () => {
  beforeEach(() => {
    setApiKey("");
  });
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("stores and reads the API key", () => {
    setApiKey("lm_test");
    expect(getApiKey()).toBe("lm_test");
  });

  it("attaches the X-API-Key header on authed calls", async () => {
    setApiKey("lm_secret");
    global.fetch = mockFetch(200, []);
    await api.listLogs({ level: "ERROR" });

    const [url, opts] = global.fetch.mock.calls[0];
    expect(opts.headers["X-API-Key"]).toBe("lm_secret");
    expect(url.toString()).toContain("/logs");
    expect(url.toString()).toContain("level=ERROR");
  });

  it("omits empty query params", async () => {
    setApiKey("lm_secret");
    global.fetch = mockFetch(200, []);
    await api.listLogs({ level: "", source: undefined, limit: 50 });

    const [url] = global.fetch.mock.calls[0];
    expect(url.toString()).not.toContain("level=");
    expect(url.toString()).not.toContain("source=");
    expect(url.toString()).toContain("limit=50");
  });

  it("does not send auth header on registration", async () => {
    global.fetch = mockFetch(201, { tenant: {}, api_key: { key: "lm_x" } });
    await api.registerTenant({ name: "A", slug: "a" });

    const [, opts] = global.fetch.mock.calls[0];
    expect(opts.headers["X-API-Key"]).toBeUndefined();
    expect(opts.method).toBe("POST");
    expect(JSON.parse(opts.body)).toEqual({ name: "A", slug: "a" });
  });

  it("throws ApiError carrying the backend detail on non-2xx", async () => {
    setApiKey("lm_secret");
    global.fetch = mockFetch(503, { detail: "Search is unavailable" });
    await expect(api.search("x")).rejects.toMatchObject({
      status: 503,
      detail: "Search is unavailable",
    });
    await expect(api.search("x")).rejects.toBeInstanceOf(ApiError);
  });
});
