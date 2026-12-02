import { randomUUID } from "node:crypto";
import { backendOrigin } from "@/lib/config/server";
import { isLive, LIVE_PATH } from "@/lib/api/health";
export const dynamic = "force-dynamic";
export async function GET() {
  const headers = new Headers({
    "Cache-Control": "no-store",
    "X-Request-ID": randomUUID(),
  });
  try {
    const response = await fetch(backendOrigin() + LIVE_PATH, {
      cache: "no-store",
      redirect: "error",
      signal: AbortSignal.timeout(3000),
    });
    const data: unknown = await response.json();
    if (!response.ok || !isLive(data)) throw new Error("Upstream unavailable");
    const id = response.headers.get("x-request-id");
    if (id && /^[0-9a-f-]{36}$/i.test(id)) headers.set("X-Request-ID", id);
    return Response.json({ status: "ok" }, { headers });
  } catch {
    return Response.json(
      {
        type: "about:blank",
        title: "Service Unavailable",
        status: 503,
        detail: "バックエンドに接続できません。",
        code: "UPSTREAM_UNAVAILABLE",
        request_id: headers.get("X-Request-ID"),
      },
      {
        status: 503,
        headers: {
          ...Object.fromEntries(headers),
          "Content-Type": "application/problem+json",
        },
      },
    );
  }
}
