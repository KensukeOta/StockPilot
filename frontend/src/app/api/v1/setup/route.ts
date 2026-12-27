import { proxySetup } from "@/lib/api/setup-proxy";

export const dynamic = "force-dynamic";

export function GET(request: Request) {
  return proxySetup({ type: "setup", method: "GET" }, request);
}

export function PUT(request: Request) {
  return proxySetup({ type: "setup", method: "PUT" }, request);
}
