import "server-only";
import { randomUUID } from "node:crypto";
import { backendOrigin } from "@/lib/config/server";

type Action = "login" | "logout" | "session";
export const BODY_LIMIT = 8192;

function failure(status: 413 | 503): Response {
  const id = randomUUID();
  return Response.json(
    {
      type: "about:blank",
      title:
        status === 413 ? "Request Entity Too Large" : "Service Unavailable",
      status,
      detail:
        status === 413
          ? "ファイルが大きすぎます。"
          : "一時的に利用できません。",
      code: status === 413 ? "FILE_TOO_LARGE" : "SERVICE_UNAVAILABLE",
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

export async function readBody(request: Request): Promise<ArrayBuffer | null> {
  const reader = request.body?.getReader();
  if (!reader) return new ArrayBuffer(0);
  const buffer = new Uint8Array(BODY_LIMIT);
  let length = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) return buffer.buffer.slice(0, length);
      if (length + value.byteLength > BODY_LIMIT) {
        await reader.cancel();
        return null;
      }
      buffer.set(value, length);
      length += value.byteLength;
    }
  } finally {
    reader.releaseLock();
  }
}

/** Fixed local upstream; never trust inbound forwarding or Host headers. */
export async function proxyAuth(
  action: Action,
  request: Request,
): Promise<Response> {
  try {
    const method = action === "session" ? "GET" : "POST";
    const headers = new Headers();
    for (const name of [
      "cookie",
      "origin",
      "x-stockpilot-csrf",
      "content-type",
    ]) {
      const value = request.headers.get(name);
      if (value !== null) headers.set(name, value);
    }
    let body: ArrayBuffer | undefined;
    if (method === "POST") {
      const length = request.headers.get("content-length");
      if (length !== null && Number(length) > BODY_LIMIT) return failure(413);
      const data = await readBody(request);
      if (data === null) return failure(413);
      body = data;
    }
    const upstream = await fetch(backendOrigin() + "/api/v1/auth/" + action, {
      method,
      headers,
      body,
      redirect: "error",
      cache: "no-store",
      signal: AbortSignal.timeout(15000),
    });
    const output = new Headers({ "Cache-Control": "no-store" });
    const id = upstream.headers.get("x-request-id");
    if (id && /^[0-9a-f-]{36}$/i.test(id)) output.set("X-Request-ID", id);
    else return failure(503);
    const expectedSuccess = action === "logout" ? 204 : 200;
    if (upstream.ok && upstream.status !== expectedSuccess) return failure(503);
    const type = upstream.headers.get("content-type");
    if (upstream.status !== 204) {
      if (
        !type ||
        !["application/json", "application/problem+json"].includes(
          type.split(";")[0].trim(),
        )
      )
        return failure(503);
      output.set("Content-Type", type);
    }
    if (
      ![200, 204, 400, 401, 403, 413, 415, 422, 429, 500, 503].includes(
        upstream.status,
      )
    )
      return failure(503);
    if (
      (upstream.status === 200 && action === "login") ||
      (upstream.status === 204 && action === "logout")
    ) {
      const cookies = upstream.headers.getSetCookie();
      if (
        cookies.length !== 1 ||
        !/^(?:stockpilot_session_dev|__Host-stockpilot_session)=/.test(
          cookies[0],
        )
      )
        return failure(503);
      output.set("Set-Cookie", cookies[0]);
    }
    const retry = upstream.headers.get("retry-after");
    if (upstream.status === 429 && retry && /^\d+$/.test(retry))
      output.set("Retry-After", retry);
    return new Response(
      upstream.status === 204 ? null : await upstream.arrayBuffer(),
      { status: upstream.status, headers: output },
    );
  } catch {
    // Never log the request, upstream exception or credentials.
    return failure(503);
  }
}
