import "server-only";
import { randomUUID } from "node:crypto";
import { BODY_LIMIT, readBody } from "@/lib/api/auth-proxy";
import { backendOrigin } from "@/lib/config/server";

type Target =
  | { type: "setup"; method: "GET" | "PUT" }
  | { type: "operation"; requestKey: string };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
function isUuid(value: unknown): value is string {
  return typeof value === "string" && value.length === 36 && UUID.test(value);
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isCount(value: unknown): value is number {
  return typeof value === "number" && Number.isSafeInteger(value) && value >= 0;
}

function isSetup(value: unknown): boolean {
  if (!isObject(value)) return false;
  const {
    start_date,
    version,
    status,
    active_count,
    initialized_count,
    uninitialized_count,
    can_change_start_date,
  } = value;
  return (
    Object.keys(value).length === 7 &&
    (start_date === null ||
      (typeof start_date === "string" &&
        start_date.length === 10 &&
        /^\d{4}-\d{2}-\d{2}$/.test(start_date))) &&
    (version === null ||
      (typeof version === "string" &&
        /^[1-9][0-9]{0,18}$/.test(version) &&
        !/\s/.test(version) &&
        BigInt(version) <= BigInt("9223372036854775807"))) &&
    (status === "unset" ||
      status === "in_progress" ||
      status === "completed") &&
    (start_date === null) === (version === null) &&
    (start_date === null) === (status === "unset") &&
    isCount(active_count) &&
    isCount(initialized_count) &&
    isCount(uninitialized_count) &&
    active_count === initialized_count + uninitialized_count &&
    typeof can_change_start_date === "boolean"
  );
}

function isOperation(value: unknown, key: string): boolean {
  if (
    !isObject(value) ||
    Object.keys(value).length !== 4 ||
    value.request_key !== key.toLowerCase()
  )
    return false;
  if (value.status === "pending")
    return value.http_status === null && value.result === null;
  // Setup is the only operation in Phase 4-D. Extend with subsequent DTOs.
  if (value.status === "success")
    return value.http_status === 200 && isSetup(value.result);
  return (
    value.status === "failed" &&
    isCount(value.http_status) &&
    value.http_status >= 400 &&
    value.http_status <= 599 &&
    isObject(value.result) &&
    Object.keys(value.result).length === 1 &&
    typeof value.result.code === "string"
  );
}

function isProblem(value: unknown, status: number, id: string): boolean {
  return (
    isObject(value) &&
    value.type === "about:blank" &&
    value.status === status &&
    value.request_id === id &&
    typeof value.title === "string" &&
    typeof value.detail === "string" &&
    typeof value.code === "string" &&
    Array.isArray(value.errors)
  );
}

const failures = {
  FILE_TOO_LARGE: [413, "Request Entity Too Large", "ファイルが大きすぎます。"],
  VALIDATION_ERROR: [
    422,
    "Unprocessable Entity",
    "入力内容を確認してください。",
  ],
  SERVICE_UNAVAILABLE: [503, "Service Unavailable", "一時的に利用できません。"],
  RESULT_UNKNOWN: [503, "Service Unavailable", "操作結果を確認してください。"],
} as const;

function failure(code: keyof typeof failures): Response {
  const [status, title, detail] = failures[code];
  const id = randomUUID();
  return Response.json(
    {
      type: "about:blank",
      title,
      status,
      detail,
      code,
      request_id: id,
      errors: [],
    },
    {
      status,
      headers: {
        "Cache-Control": "no-store",
        "Content-Type": "application/problem+json",
        "X-Request-ID": id,
      },
    },
  );
}

export async function proxySetup(
  target: Target,
  request: Request,
): Promise<Response> {
  let mutationDispatched = false;
  const unavailable = () =>
    failure(mutationDispatched ? "RESULT_UNKNOWN" : "SERVICE_UNAVAILABLE");
  try {
    const method = target.type === "setup" ? target.method : "GET";
    if (target.type === "operation" && !isUuid(target.requestKey))
      return failure("VALIDATION_ERROR");
    const path =
      target.type === "setup"
        ? "/setup"
        : "/operations/" + target.requestKey.toLowerCase();
    const headers = new Headers();
    for (const name of [
      "cookie",
      "origin",
      "x-stockpilot-csrf",
      "content-type",
      "idempotency-key",
      "x-stockpilot-activity",
    ]) {
      if (target.type === "operation" && name === "x-stockpilot-activity")
        continue;
      const value = request.headers.get(name);
      if (value !== null) headers.set(name, value);
    }
    let body: ArrayBuffer | undefined;
    if (method === "PUT") {
      const length = request.headers.get("content-length");
      if (length !== null && Number(length) > BODY_LIMIT)
        return failure("FILE_TOO_LARGE");
      const data = await readBody(request);
      if (data === null) return failure("FILE_TOO_LARGE");
      body = data;
    }
    const url = backendOrigin() + "/api/v1" + path;
    mutationDispatched = method === "PUT";
    const upstream = await fetch(url, {
      method,
      headers,
      body,
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    const id = upstream.headers.get("x-request-id");
    const contentType = upstream.headers.get("content-type");
    if (
      !isUuid(id) ||
      !contentType ||
      contentType.split(";")[0].trim() !==
        (upstream.status === 200
          ? "application/json"
          : "application/problem+json") ||
      ![200, 400, 401, 403, 404, 409, 413, 415, 422, 429, 500, 503].includes(
        upstream.status,
      )
    )
      return unavailable();
    const output = new Headers({
      "Cache-Control": "no-store",
      "Content-Type": contentType,
      "X-Request-ID": id,
    });
    const retry = upstream.headers.get("retry-after");
    if (upstream.status === 429 && retry && /^\d+$/.test(retry))
      output.set("Retry-After", retry);
    const data = await upstream.arrayBuffer();
    const decoded: unknown = JSON.parse(new TextDecoder().decode(data));
    const valid =
      upstream.status === 200
        ? target.type === "setup"
          ? isSetup(decoded)
          : isOperation(decoded, target.requestKey)
        : isProblem(decoded, upstream.status, id);
    if (!valid) return unavailable();
    return new Response(data, {
      status: upstream.status,
      headers: output,
    });
  } catch {
    // A mutation may already have committed. Never report a definite failure.
    return unavailable();
  }
}
