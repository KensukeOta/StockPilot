// @vitest-environment node
import { beforeEach, expect, test, vi } from "vitest";

vi.mock("server-only", () => ({}));

import { GET } from "@/app/api/v1/health/live/route";

beforeEach(() => {
  vi.stubEnv("APP_RUNTIME", "local");
  vi.stubEnv("BACKEND_ORIGIN", "http://127.0.0.1:8000");
});

test("fixed upstream", async () => {
  const fetcher = vi.fn().mockResolvedValue(Response.json({ status: "ok" }));
  vi.stubGlobal("fetch", fetcher);

  const response = await GET();

  expect(response.status).toBe(200);
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(fetcher).toHaveBeenCalledWith(
    "http://127.0.0.1:8000/api/v1/health/live",
    expect.objectContaining({ redirect: "error" }),
  );
});

test("compose upstream", async () => {
  vi.stubEnv("APP_RUNTIME", "compose");
  vi.stubEnv("BACKEND_ORIGIN", "http://api:8000");

  const fetcher = vi.fn().mockResolvedValue(Response.json({ status: "ok" }));
  vi.stubGlobal("fetch", fetcher);

  const response = await GET();

  expect(response.status).toBe(200);
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(fetcher).toHaveBeenCalledWith(
    "http://api:8000/api/v1/health/live",
    expect.objectContaining({ redirect: "error" }),
  );
});

test("offline", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));

  expect((await GET()).status).toBe(503);
});

test("invalid origin", async () => {
  vi.stubEnv("BACKEND_ORIGIN", "https://example.com");

  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);

  expect((await GET()).status).toBe(503);
  expect(fetcher).not.toHaveBeenCalled();
});

test("compose rejects local upstream", async () => {
  vi.stubEnv("APP_RUNTIME", "compose");

  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);

  expect((await GET()).status).toBe(503);
  expect(fetcher).not.toHaveBeenCalled();
});

test("local rejects compose upstream", async () => {
  vi.stubEnv("BACKEND_ORIGIN", "http://api:8000");

  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);

  expect((await GET()).status).toBe(503);
  expect(fetcher).not.toHaveBeenCalled();
});
