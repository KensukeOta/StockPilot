import { defineConfig } from "vitest/config";
import { fileURLToPath } from "node:url";

export default defineConfig({
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.test.{ts,tsx}"],
    coverage: {
      provider: "v8",
      include: [
        "src/lib/api/**/*.ts",
        "src/features/**/*.tsx",
        "src/components/**/*.tsx",
        "src/app/api/**/*.ts",
        "src/lib/config/**/*.ts",
      ],
      reporter: ["text", "html"],
    },
  },
});
