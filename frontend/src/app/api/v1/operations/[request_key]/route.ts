import { proxySetup } from "@/lib/api/setup-proxy";

export const dynamic = "force-dynamic";

export async function GET(
  request: Request,
  context: { params: Promise<{ request_key: string }> },
) {
  const { request_key } = await context.params;
  return proxySetup({ type: "operation", requestKey: request_key }, request);
}
