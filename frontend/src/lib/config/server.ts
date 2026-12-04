import "server-only";
export function backendOrigin(): string {
  const url = new URL(process.env.BACKEND_ORIGIN ?? "http://127.0.0.1:8000");
  const compose = process.env.APP_RUNTIME === "compose";
  if (
    url.protocol !== "http:" ||
    url.hostname !== (compose ? "api" : "127.0.0.1") ||
    (compose && url.port !== "8000") ||
    url.username ||
    url.password ||
    url.pathname !== "/" ||
    url.search ||
    url.hash
  )
    throw new Error("Invalid backend origin");
  return url.origin;
}
