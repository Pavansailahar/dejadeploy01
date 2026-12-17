import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  analyzePR,
  API_BASE,
  fetchPR,
  fetchPRs,
  getReplaySSEUrl,
  submitFeedback,
} from "./api";

function mockJson(body: unknown, status = 200) {
  return vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    statusText: "OK",
    json: async () => body,
    text: async () => JSON.stringify(body),
  });
}

describe("api client", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it("fetches PRs from the configured API base without caching", async () => {
    const fetchMock = mockJson([]);
    vi.stubGlobal("fetch", fetchMock);

    await fetchPRs();

    expect(fetchMock).toHaveBeenCalledWith(
      `${API_BASE}/prs`,
      expect.objectContaining({
        cache: "no-store",
        headers: expect.objectContaining({ "Content-Type": "application/json" }),
      })
    );
  });

  it("interpolates the PR number", async () => {
    const fetchMock = mockJson({ pr: null });
    vi.stubGlobal("fetch", fetchMock);

    await fetchPR(412);

    expect(fetchMock.mock.calls[0][0]).toBe(`${API_BASE}/prs/412`);
  });

  it("posts analyze requests with the memory flag", async () => {
    const fetchMock = mockJson({ risk_score: 10 });
    vi.stubGlobal("fetch", fetchMock);

    await analyzePR(412, true);

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(`${API_BASE}/prs/412/analyze`);
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ memory_enabled: true });
  });

  it("posts reviewer feedback to the analysis endpoint", async () => {
    const fetchMock = mockJson({ status: "recorded" });
    vi.stubGlobal("fetch", fetchMock);

    await submitFeedback(7, {
      warning_id: "w1",
      verdict: "not_relevant",
      reason: "safeguard present",
      reviewer: "meera.j",
    });

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe(`${API_BASE}/analyses/7/feedback`);
    expect(JSON.parse(init.body).verdict).toBe("not_relevant");
  });

  it("throws a descriptive error when the API fails", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: false,
      status: 401,
      statusText: "Unauthorized",
      text: async () => "missing token",
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(fetchPRs()).rejects.toThrow("API 401: missing token");
  });

  it("adds the admin token header and SSE query parameter when configured", async () => {
    vi.resetModules();
    vi.stubEnv("NEXT_PUBLIC_ADMIN_TOKEN", "secret-admin");
    const fetchMock = mockJson([]);
    vi.stubGlobal("fetch", fetchMock);

    const api = await import("./api");
    await api.fetchPRs();

    expect(fetchMock.mock.calls[0][1].headers["X-DejaDeploy-Token"]).toBe("secret-admin");
    expect(api.getReplaySSEUrl()).toContain("?token=secret-admin");
  });

  it("builds a clean SSE URL when no admin token is set", () => {
    vi.stubEnv("NEXT_PUBLIC_ADMIN_TOKEN", "");
    expect(getReplaySSEUrl()).not.toContain("?token=");
  });
});
