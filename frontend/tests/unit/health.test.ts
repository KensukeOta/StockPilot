import { expect, test, vi } from "vitest";
import { checkHealth, isLive } from "@/lib/api/health";
test("valid response", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        Response.json({ status: "ok" }, { headers: { "x-request-id": "abc" } }),
      ),
  );
  expect(await checkHealth()).toEqual({ requestId: "abc" });
});
test("HTTP error", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(new Response(null, { status: 503 })),
  );
  await expect(checkHealth()).rejects.toThrow();
});
test("invalid body", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(Response.json({ status: "wrong" })),
  );
  await expect(checkHealth()).rejects.toThrow();
});
test("network error", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  await expect(checkHealth()).rejects.toThrow();
});

test.each([null, undefined, 1, "ok", {}, [], { status: "wrong" }])(
  "rejects invalid live value %#",
  (value) => {
    expect(isLive(value)).toBe(false);
  },
);

test("missing request ID and fixed request options", async () => {
  const fetcher = vi.fn().mockResolvedValue(Response.json({ status: "ok" }));
  vi.stubGlobal("fetch", fetcher);
  expect(await checkHealth()).toEqual({ requestId: null });
  expect(fetcher).toHaveBeenCalledWith(
    "/api/v1/health/live",
    expect.objectContaining({
      cache: "no-store",
      signal: expect.any(AbortSignal),
    }),
  );
});

test("invalid JSON", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("invalid")));
  await expect(checkHealth()).rejects.toThrow();
});
