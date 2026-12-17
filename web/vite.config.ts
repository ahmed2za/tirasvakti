import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    proxy: { "/api": "http://127.0.0.1:8000" },
    // error-codes.test.ts reads the backend's error codes; vite 8 blocks files outside web/ otherwise.
    fs: { allow: [".", "../backend/src/tirasvakti"] },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["src/test-setup.ts"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/main.tsx", "src/test-setup.ts", "src/test/**", "src/**/*.test.{ts,tsx}"],
      thresholds: { lines: 90, branches: 90, functions: 90, statements: 90 },
    },
  },
});
