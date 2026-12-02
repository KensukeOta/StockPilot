import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { HealthPanel } from "@/features/development/health-panel";
test("successful check", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(Response.json({ status: "ok" })),
  );
  render(<HealthPanel />);
  expect(screen.getByRole("status")).toHaveTextContent("未確認");
  await userEvent.click(screen.getByRole("button"));
  expect(await screen.findByText("接続成功")).toBeInTheDocument();
});
test("failure and retry", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockRejectedValueOnce(new Error("offline"))
      .mockResolvedValueOnce(Response.json({ status: "ok" })),
  );
  render(<HealthPanel />);
  await userEvent.click(screen.getByRole("button"));
  expect(await screen.findByText("接続失敗")).toBeInTheDocument();
  await userEvent.click(screen.getByRole("button"));
  expect(await screen.findByText("接続成功")).toBeInTheDocument();
});
