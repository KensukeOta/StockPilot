"use client";
import { useState } from "react";
import { StatusCard } from "@/components/ui/status-card";
import { checkHealth } from "@/lib/api/health";
export function HealthPanel() {
  const [state, setState] = useState<"idle" | "loading" | "ok" | "error">(
    "idle",
  );
  const [requestId, setRequestId] = useState<string | null>(null);
  async function refresh() {
    setState("loading");
    setRequestId(null);
    try {
      const result = await checkHealth();
      setRequestId(result.requestId);
      setState("ok");
    } catch {
      setState("error");
    }
  }
  return (
    <div className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <StatusCard title="フロントエンド">
          <p className="text-success">表示成功</p>
        </StatusCard>
        <StatusCard title="バックエンド">
          <p
            role="status"
            className={
              state === "error"
                ? "text-danger"
                : state === "ok"
                  ? "text-success"
                  : "text-muted"
            }
          >
            {
              {
                idle: "未確認",
                loading: "確認中",
                ok: "接続成功",
                error: "接続失敗",
              }[state]
            }
          </p>
        </StatusCard>
      </div>
      <button
        type="button"
        disabled={state === "loading"}
        onClick={refresh}
        className="rounded-md bg-primary px-4 py-3 font-semibold text-white disabled:opacity-60"
      >
        接続を確認
      </button>
      {requestId && (
        <p className="break-all text-sm text-muted">Request ID: {requestId}</p>
      )}
    </div>
  );
}
