import { afterEach, beforeEach, expect, test, vi } from "vitest";

vi.mock("server-only", () => ({}));

import { GET as setup, PUT as update } from "@/app/api/v1/setup/route";
import { GET as operation } from "@/app/api/v1/operations/[request_key]/route";

const KEY = "12345678-1234-4234-8234-123456789abc";
const BODY = '{"start_date":"2026-01-01","expected_version":null}';

function request(method: "GET" | "PUT", body?: string) {
  return new Request("http://localhost:3000/api/v1/setup", {
    method,
    body,
    headers: {
      Cookie: "stockpilot_session_dev=synthetic",
      Origin: "http://localhost:3000",
      "Content-Type": "application/json",
      "X-StockPilot-CSRF": "1",
      "Idempotency-Key": KEY,
      "X-StockPilot-Activity": "user",
      "X-Forwarded-For": "192.0.2.4",
    },
  });
}

const DTO = {
  start_date: "2026-01-01",
  version: "2",
  status: "in_progress",
  active_count: 0,
  initialized_count: 0,
  uninitialized_count: 0,
  can_change_start_date: true,
};

function upstream(
  status = 200,
  body: unknown = status === 200
    ? DTO
    : {
        type: "about:blank",
        title: "Error",
        status,
        detail: "Test error",
        code: status === 409 ? "VERSION_CONFLICT" : "RATE_LIMITED",
        request_id: KEY,
        errors: [],
      },
) {
  return Response.json(body, {
    status,
    headers: {
      "Content-Type":
        status === 200 ? "application/json" : "application/problem+json",
      "X-Request-ID": KEY,
      "Retry-After": "3",
      "Set-Cookie": "unexpected=secret",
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

test("setup forwards only allowed headers and keeps version conflict", async () => {
  const fetcher = vi.fn().mockResolvedValue(upstream(409));
  vi.stubGlobal("fetch", fetcher);
  const response = await update(request("PUT", BODY));
  expect(response.status).toBe(409);
  expect(response.headers.get("cache-control")).toBe("no-store");
  expect(response.headers.has("set-cookie")).toBe(false);
  const [url, options] = fetcher.mock.calls[0];
  expect(url).toBe("http://127.0.0.1:8000/api/v1/setup");
  expect(options.method).toBe("PUT");
  expect(options.headers.get("idempotency-key")).toBe(KEY);
  expect(options.headers.get("x-stockpilot-activity")).toBe("user");
  expect(options.headers.get("x-stockpilot-csrf")).toBe("1");
  expect(options.headers.has("x-forwarded-for")).toBe(false);
  expect(new TextDecoder().decode(options.body)).toBe(BODY);
});

test("setup and operation reads use fixed paths; polling drops activity", async () => {
  const fetcher = vi
    .fn()
    .mockResolvedValueOnce(upstream())
    .mockResolvedValueOnce(
      upstream(200, {
        request_key: KEY,
        status: "success",
        http_status: 200,
        result: DTO,
      }),
    );
  vi.stubGlobal("fetch", fetcher);
  expect((await setup(request("GET"))).status).toBe(200);
  expect(
    (
      await operation(request("GET"), {
        params: Promise.resolve({ request_key: KEY.toUpperCase() }),
      })
    ).status,
  ).toBe(200);
  expect(fetcher.mock.calls[1][0]).toBe(
    "http://127.0.0.1:8000/api/v1/operations/" + KEY,
  );
  expect(fetcher.mock.calls[1][1].headers.has("x-stockpilot-activity")).toBe(
    false,
  );
  expect(fetcher.mock.calls[1][1].body).toBeUndefined();
});

test("invalid operation path and oversized body never reach upstream", async () => {
  const fetcher = vi.fn();
  vi.stubGlobal("fetch", fetcher);
  expect(
    (
      await operation(request("GET"), {
        params: Promise.resolve({ request_key: "../auth/session" }),
      })
    ).status,
  ).toBe(422);
  expect(
    (
      await operation(request("GET"), {
        params: Promise.resolve({ request_key: KEY + "\n" }),
      })
    ).status,
  ).toBe(422);
  expect((await update(request("PUT", "x".repeat(8193)))).status).toBe(413);
  expect(fetcher).not.toHaveBeenCalled();
});

test("upstream failure is unknown for update, unavailable for read", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("secret")));
  const mutation = await update(request("PUT", BODY));
  expect(mutation.status).toBe(503);
  expect((await mutation.json()).code).toBe("RESULT_UNKNOWN");
  const read = await setup(request("GET"));
  expect((await read.json()).code).toBe("SERVICE_UNAVAILABLE");
});

test("unexpected upstream response after dispatch is result unknown", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("not JSON")));
  expect((await (await update(request("PUT", BODY))).json()).code).toBe(
    "RESULT_UNKNOWN",
  );
});

test("rate-limit retry header is preserved", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(upstream(429)));
  const response = await setup(request("GET"));
  expect(response.status).toBe(429);
  expect(response.headers.get("retry-after")).toBe("3");
});

test.each([
  {},
  { ...DTO, version: 2 },
  { ...DTO, version: "9223372036854775808" },
  { ...DTO, internal: "private" },
])(
  "malformed success after dispatch is not reported as success: %j",
  async (body) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(upstream(200, body)));
    const response = await update(request("PUT", BODY));
    expect(response.status).toBe(503);
    expect((await response.json()).code).toBe("RESULT_UNKNOWN");
  },
);

test("rejects a mismatched operation result key and malformed problem", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(
        upstream(200, {
          request_key: "00000000-0000-0000-0000-000000000000",
          status: "success",
          http_status: 200,
          result: DTO,
        }),
      )
      .mockResolvedValueOnce(upstream(409, { code: "VERSION_CONFLICT" })),
  );
  const read = await operation(request("GET"), {
    params: Promise.resolve({ request_key: KEY }),
  });
  expect((await read.json()).code).toBe("SERVICE_UNAVAILABLE");
  expect((await (await update(request("PUT", BODY))).json()).code).toBe(
    "RESULT_UNKNOWN",
  );
});

test("preserves valid pending and failed operation results", async () => {
  const pending = {
    request_key: KEY,
    status: "pending",
    http_status: null,
    result: null,
  };
  const failed = {
    request_key: KEY,
    status: "failed",
    http_status: 409,
    result: { code: "INVALID_STATE" },
  };
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(upstream(200, pending))
      .mockResolvedValueOnce(upstream(200, failed)),
  );
  for (const expected of [pending, failed]) {
    const response = await operation(request("GET"), {
      params: Promise.resolve({ request_key: KEY }),
    });
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual(expected);
  }
});
