import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import vue from "@vitejs/plugin-vue";
import license from "rollup-plugin-license";
import { defineConfig } from "vitest/config";

export default defineConfig({
  // Relative, so the built page works wherever the server mounts it.
  base: "./",
  plugins: [
    vue(),
    tailwindcss(),
    license({
      thirdParty: {
        allow: {
          test: "(MIT OR ISC OR BSD-2-Clause OR BSD-3-Clause OR Apache-2.0)",
          failOnUnlicensed: true,
          failOnViolation: true,
        },
        output: fileURLToPath(
          new URL("../assets/webapp/app/THIRD-PARTY-LICENSES.txt", import.meta.url),
        ),
      },
    }),
  ],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  build: {
    outDir: "../assets/webapp/app",
    emptyOutDir: true,
  },
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.ts"],
    restoreMocks: true,
    unstubGlobals: true,
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,vue}"],
      exclude: ["src/api/generated/**", "src/**/*.d.ts"],
      // SonarQube resolves lcov paths from the repository root.
      reporter: ["text", ["lcov", { projectRoot: ".." }]],
      thresholds: { perFile: true, lines: 100, branches: 100, functions: 100, statements: 100 },
    },
  },
});
