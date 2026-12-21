import { proxyAuth } from "@/lib/api/auth-proxy";

export const dynamic = "force-dynamic";

export function POST(request: Request) {
  return proxyAuth("logout", request);
}
