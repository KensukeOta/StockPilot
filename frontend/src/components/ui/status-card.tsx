import type { ReactNode } from "react";
export function StatusCard({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <section className="rounded-lg border border-divider bg-panel p-5">
      <h2 className="font-semibold">{title}</h2>
      {children}
    </section>
  );
}
