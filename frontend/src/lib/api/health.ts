export const LIVE_PATH = "/api/v1/health/live";
export function isLive(value: unknown): value is { status: "ok" } {
  return (
    typeof value === "object" &&
    value !== null &&
    "status" in value &&
    value.status === "ok"
  );
}
export async function checkHealth(): Promise<{ requestId: string | null }> {
  const response = await fetch(LIVE_PATH, {
    cache: "no-store",
    signal: AbortSignal.timeout(6000),
  });
  if (!response.ok) throw new Error("Health request failed");
  const data: unknown = await response.json();
  if (!isLive(data)) throw new Error("Invalid health response");
  return { requestId: response.headers.get("x-request-id") };
}
