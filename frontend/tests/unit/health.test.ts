import { expect, test, vi } from "vitest";
import { checkHealth } from "@/lib/api/health";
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
