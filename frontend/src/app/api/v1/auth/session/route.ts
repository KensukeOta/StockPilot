import { proxyAuth } from "@/lib/api/auth-proxy";

export const dynamic = "force-dynamic";

export function GET(request: Request) {
  return proxyAuth("session", request);
}
