import path from "node:path";
import { defineConfig } from "vitest/config";

/** `@/…` is a Next alias; tests import app route handlers, so vitest needs it too. */
export default defineConfig({
  resolve: {
    alias: { "@": path.resolve(__dirname, "src") },
  },
  test: {
    include: ["src/**/*.test.ts"],
  },
});
