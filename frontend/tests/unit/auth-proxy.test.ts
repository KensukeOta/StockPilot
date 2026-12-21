// @vitest-environment node
import { afterEach, beforeEach, expect, test, vi } from "vitest";

vi.mock("server-only", () => ({}));
import { POST as login } from "@/app/api/v1/auth/login/route";
import { POST as logout } from "@/app/api/v1/auth/logout/route";
import { GET as session } from "@/app/api/v1/auth/session/route";

const ID = "12345678-1234-4234-8234-123456789abc";
const COOKIE =
  "stockpilot_session_dev=synthetic; Path=/; HttpOnly; SameSite=Lax";
function request(action: string, body?: string) {
  return new Request("http://localhost:3000/api/v1/auth/" + action, {
    method: action === "session" ? "GET" : "POST",
    body,
    headers: {
      "Content-Type": "application/json",
      Origin: "http://localhost:3000",
      "X-StockPilot-CSRF": "1",
      Cookie: "stockpilot_session_dev=previous",
      "X-Forwarded-For": "192.0.2.123",
      Forwarded: "for=192.0.2.123",
    },
  });
}

beforeEach(() => {
  vi.stubEnv("APP_RUNTIME", "local");
  vi.stubEnv("BACKEND_ORIGIN", "http://127.0.0.1:8000");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

test("login forwards cookie and origin, never spoofable forwarding headers", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValue(
      Response.json(
        { id: "1", email: "fixture@example.invalid" },
        { headers: { "X-Request-ID": ID, "Set-Cookie": COOKIE } },
      ),
    );
  vi.stubGlobal("fetch", fetcher);
  const response = await login(request("login", '{"email":"fixture"}'));
  expect(response.status).toBe(200);
  expect(response.headers.getSetCookie()).toEqual([COOKIE]);
  expect(response.headers.get("cache-control")).toBe("no-store");
  const [url, options] = fetcher.mock.calls[0];
  expect(url).toBe("http://127.0.0.1:8000/api/v1/auth/login");
  expect(options.headers.get("origin")).toBe("http://localhost:3000");
  expect(options.headers.get("cookie")).toBe("stockpilot_session_dev=previous");
  expect(options.headers.has("forwarded")).toBe(false);
  expect(options.headers.has("x-forwarded-for")).toBe(false);
  expect(options.redirect).toBe("error");
  expect(new TextDecoder().decode(options.body)).toBe('{"email":"fixture"}');
});

test("reject oversized actual request bytes before forwarding", async () => {
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  expect((await login(request("login", "x".repeat(8193)))).status).toBe(413);
  expect(fetcher).not.toHaveBeenCalled();
});

test("logout preserves empty 204 and cookie removal", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      new Response(null, {
        status: 204,
        headers: { "X-Request-ID": ID, "Set-Cookie": COOKIE + "; Max-Age=0" },
      }),
    ),
  );
  const response = await logout(request("logout"));
  expect(response.status).toBe(204);
  expect(await response.text()).toBe("");
  expect(response.headers.getSetCookie()).toEqual([COOKIE + "; Max-Age=0"]);
});

test("session forwards rate limiting but not unexpected cookie", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      Response.json(
        { code: "RATE_LIMITED" },
        {
          status: 429,
          headers: {
            "Content-Type": "application/problem+json",
            "X-Request-ID": ID,
            "Retry-After": "7",
            "Set-Cookie": COOKIE,
          },
        },
      ),
    ),
  );
  const response = await session(request("session"));
  expect(response.status).toBe(429);
  expect(response.headers.get("retry-after")).toBe("7");
  expect(response.headers.getSetCookie()).toEqual([]);
});

test("upstream exception never reaches client", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockRejectedValue(new Error("private detail")),
  );
  const response = await login(request("login"));
  expect(response.status).toBe(503);
  expect(await response.text()).not.toContain("private detail");
});

test("declared body over limit is rejected without fetching", async () => {
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  const incoming = new Request("http://localhost:3000/api/v1/auth/login", {
    method: "POST",
    headers: { "Content-Length": "8193" },
  });
  expect((await login(incoming)).status).toBe(413);
  expect(fetcher).not.toHaveBeenCalled();
});

test("missing origin stays missing and query is not forwarded", async () => {
  const fetcher = vi.fn().mockResolvedValue(
    Response.json(
      { code: "CSRF_REJECTED" },
      {
        status: 403,
        headers: {
          "X-Request-ID": ID,
          "Content-Type": "application/problem+json",
        },
      },
    ),
  );
  vi.stubGlobal("fetch", fetcher);
  const incoming = new Request(
    "http://localhost:3000/api/v1/auth/login?ignored=fixture",
    { method: "POST" },
  );
  expect((await login(incoming)).status).toBe(403);
  const [url, options] = fetcher.mock.calls[0];
  expect(url).toBe("http://127.0.0.1:8000/api/v1/auth/login");
  expect(options.headers.has("origin")).toBe(false);
});

test.each([
  () => Response.json({ id: "1" }),
  () => new Response("private HTML", { headers: { "X-Request-ID": ID } }),
  () => new Response(null, { status: 204, headers: { "X-Request-ID": ID } }),
])("unexpected login upstream response %#", async (upstream) => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(upstream()));
  expect((await login(request("login"))).status).toBe(503);
});

test.each([
  { cookies: [] },
  { cookies: ["unrelated=fixture"] },
  { cookies: [COOKIE, COOKIE] },
])("reject incomplete or unexpected login cookies %#", async ({ cookies }) => {
  const headers = new Headers({ "X-Request-ID": ID });
  for (const cookie of cookies) headers.append("Set-Cookie", cookie);
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        Response.json(
          { id: "1", email: "fixture@example.invalid" },
          { headers },
        ),
      ),
  );
  const response = await login(request("login"));
  expect(response.status).toBe(503);
  expect(response.headers.getSetCookie()).toEqual([]);
});
