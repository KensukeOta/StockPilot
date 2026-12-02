import { HealthPanel } from "@/features/development/health-panel";
export default function Page() {
  return (
    <main className="mx-auto max-w-3xl space-y-6 p-5 sm:p-10">
      <header className="border-b border-divider pb-5">
        <p className="text-2xl font-bold">StockPilot</p>
        <p className="text-muted">Development Foundation · v0.1.0</p>
      </header>
      <h1 className="text-xl font-bold">開発環境ステータス</h1>
      <p className="text-muted">
        開発専用の接続確認ページです。業務画面ではありません。
      </p>
      <HealthPanel />
    </main>
  );
}
