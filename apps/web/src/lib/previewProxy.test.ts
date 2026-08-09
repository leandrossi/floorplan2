import { describe, expect, it, vi } from "vitest";

import { forwardedHeaders, upstreamPath, waitForUpstreamReady } from "./previewProxy";

describe("preview API cold-start proxy", () => {
  it("retries retryable Render failures until health succeeds", async () => {
    const fetcher = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(new Response("bad gateway", { status: 502 }))
      .mockResolvedValueOnce(new Response("starting", { status: 503 }))
      .mockResolvedValueOnce(Response.json({ status: "ok" }));
    let clock = 0;
    const sleeper = vi.fn(async (milliseconds: number) => {
      clock += milliseconds;
    });

    const result = await waitForUpstreamReady({
      fetcher,
      now: () => clock,
      origin: "https://preview-api.example",
      readyWindowMs: 20_000,
      sleeper,
    });

    expect(result.response.status).toBe(200);
    expect(result.attempts).toBe(3);
    expect(fetcher).toHaveBeenCalledTimes(3);
    expect(sleeper).toHaveBeenNthCalledWith(1, 1_000);
    expect(sleeper).toHaveBeenNthCalledWith(2, 2_000);
  });

  it("does not retry non-transient health failures", async () => {
    const fetcher = vi.fn<typeof fetch>().mockResolvedValue(new Response("unauthorized", { status: 401 }));
    const sleeper = vi.fn(async () => undefined);

    const result = await waitForUpstreamReady({
      fetcher,
      origin: "https://preview-api.example",
      sleeper,
    });

    expect(result.response.status).toBe(401);
    expect(result.attempts).toBe(1);
    expect(sleeper).not.toHaveBeenCalled();
  });

  it("maps health separately and encodes path segments", () => {
    expect(upstreamPath(["health"])).toBe("/health");
    expect(upstreamPath(["projects", "a b"])).toBe("/api/projects/a%20b");
  });

  it("removes hop-by-hop request headers", () => {
    const headers = forwardedHeaders(
      new Headers({ Authorization: "Bearer test", Connection: "keep-alive", Host: "wrong.example" }),
    );
    expect(headers.get("authorization")).toBe("Bearer test");
    expect(headers.has("connection")).toBe(false);
    expect(headers.has("host")).toBe(false);
  });
});
