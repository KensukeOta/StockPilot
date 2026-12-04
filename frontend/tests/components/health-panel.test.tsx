// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { HealthPanel } from "@/features/development/health-panel";
afterEach(cleanup);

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

test("pending request disables the button and displays request ID on success", async () => {
  let resolve!: (response: Response) => void;
  const pending = new Promise<Response>((done) => {
    resolve = done;
  });
  const fetcher = vi.fn().mockReturnValue(pending);
  vi.stubGlobal("fetch", fetcher);
  render(<HealthPanel />);
  const button = screen.getByRole("button", { name: "接続を確認" });
  await userEvent.click(button);
  expect(button).toBeDisabled();
  expect(screen.getByRole("status")).toHaveTextContent("確認中");
  await userEvent.click(button);
  expect(fetcher).toHaveBeenCalledTimes(1);
  resolve(
    Response.json({ status: "ok" }, { headers: { "x-request-id": "abc" } }),
  );
  expect(await screen.findByText("Request ID: abc")).toBeInTheDocument();
  expect(button).toBeEnabled();
});

test("retry clears the previous request ID", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(
        Response.json({ status: "ok" }, { headers: { "x-request-id": "abc" } }),
      )
      .mockRejectedValueOnce(new Error("offline")),
  );
  render(<HealthPanel />);
  const button = screen.getByRole("button");
  await userEvent.click(button);
  expect(await screen.findByText("Request ID: abc")).toBeInTheDocument();
  await userEvent.click(button);
  expect(await screen.findByText("接続失敗")).toBeInTheDocument();
  expect(screen.queryByText("Request ID: abc")).not.toBeInTheDocument();
});
