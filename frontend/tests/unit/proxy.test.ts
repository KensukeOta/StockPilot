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

test("preserves upstream request ID", async () => {
  const id = "12345678-1234-4234-8234-123456789abc";
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        Response.json({ status: "ok" }, { headers: { "x-request-id": id } }),
      ),
  );
  const response = await GET();
  expect(response.headers.get("x-request-id")).toBe(id);
  expect(await response.json()).toEqual({ status: "ok" });
});

test("replaces invalid upstream request ID", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        Response.json(
          { status: "ok" },
          { headers: { "x-request-id": "invalid" } },
        ),
      ),
  );
  const response = await GET();
  expect(response.headers.get("x-request-id")).toMatch(/^[0-9a-f-]{36}$/i);
});

test.each([
  () => Response.json({ status: "wrong" }),
  () => Response.json({ status: "ok" }, { status: 500 }),
  () => new Response("invalid"),
])("rejects invalid upstream response %#", async (makeResponse) => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(makeResponse()));
  const response = await GET();
  expect(response.status).toBe(503);
  expect(response.headers.get("content-type")).toContain(
    "application/problem+json",
  );
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(await response.json()).toMatchObject({
    status: 503,
    code: "UPSTREAM_UNAVAILABLE",
    request_id: response.headers.get("x-request-id"),
  });
});

test("does not disclose upstream exception", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockRejectedValue(new Error("private-upstream-detail")),
  );
  const response = await GET();
  expect(response.status).toBe(503);
  expect(await response.text()).not.toContain("private-upstream-detail");
});
