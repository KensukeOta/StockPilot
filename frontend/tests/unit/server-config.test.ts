import { beforeEach, expect, test, vi } from "vitest";

vi.mock("server-only", () => ({}));
import { backendOrigin } from "@/lib/config/server";

beforeEach(() => {
  vi.stubEnv("APP_RUNTIME", "local");
  vi.stubEnv("BACKEND_ORIGIN", undefined);
});

test("default local origin", () => {
  expect(backendOrigin()).toBe("http://127.0.0.1:8000");
});

test.each([
  "https://127.0.0.1:8000",
  "http://localhost:8000",
  "http://user:secret@127.0.0.1:8000",
  "http://127.0.0.1:8000/path",
  "http://127.0.0.1:8000?q=1",
  "http://127.0.0.1:8000/#fragment",
  "not-a-url",
])("rejects invalid origin %#", (origin) => {
  vi.stubEnv("BACKEND_ORIGIN", origin);
  expect(() => backendOrigin()).toThrow();
});

test("compose rejects wrong port", () => {
  vi.stubEnv("APP_RUNTIME", "compose");
  vi.stubEnv("BACKEND_ORIGIN", "http://api:8001");
  expect(() => backendOrigin()).toThrow();
});
