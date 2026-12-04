// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { StatusCard } from "@/components/ui/status-card";

afterEach(cleanup);

test("renders heading and children", () => {
  render(
    <StatusCard title="在庫">
      <p>確認済み</p>
    </StatusCard>,
  );
  expect(
    screen.getByRole("heading", { level: 2, name: "在庫" }),
  ).toBeInTheDocument();
  expect(screen.getByText("確認済み")).toBeInTheDocument();
});
