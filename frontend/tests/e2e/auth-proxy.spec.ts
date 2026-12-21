import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";

// The Compose test API specifies the host-facing origin, while Playwright
// connects over the private web service. Explicitly model that origin here.
const headers = {
  Origin: "http://localhost:3100",
  "X-StockPilot-CSRF": "1",
};

test("auth proxy forwards rejection, CSRF and logout contracts", async ({
  request,
}) => {
  const session = await request.get("/api/v1/auth/session");
  expect(session.status()).toBe(401);
  expect(await session.json()).toMatchObject({ code: "UNAUTHENTICATED" });

  const rejected = await request.post("/api/v1/auth/login", { data: {} });
  expect(rejected.status()).toBe(403);
  expect(await rejected.json()).toMatchObject({ code: "CSRF_REJECTED" });

  const wrongType = await request.post("/api/v1/auth/login", {
    headers: { ...headers, "Content-Type": "text/plain" },
    data: "{}",
  });
  expect(wrongType.status()).toBe(415);
  expect(wrongType.headers()["set-cookie"]).toBeUndefined();
  expect(wrongType.headers()["cache-control"]).toBe("no-store");
  expect(await wrongType.json()).toMatchObject({
    code: "UNSUPPORTED_MEDIA_TYPE",
    request_id: wrongType.headers()["x-request-id"],
  });

  const invalid = await request.post("/api/v1/auth/login", {
    headers,
    data: {
      email: `fixture-${randomUUID()}@example.invalid`,
      password: "synthetic invalid password",
    },
  });
  expect(invalid.status()).toBe(401);
  expect(invalid.headers()["set-cookie"]).toBeUndefined();
  expect(invalid.headers()["cache-control"]).toBe("no-store");
  expect(await invalid.json()).toMatchObject({
    code: "UNAUTHENTICATED",
    request_id: invalid.headers()["x-request-id"],
  });

  const logout = await request.post("/api/v1/auth/logout", { headers });
  expect(logout.status()).toBe(204);
  expect(await logout.text()).toBe("");
  expect(logout.headers()["set-cookie"]).toContain("Max-Age=0");
});
