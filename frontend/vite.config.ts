import { readFileSync } from "node:fs";
import { availableParallelism } from "node:os";
import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import vue from "@vitejs/plugin-vue";
import license from "rollup-plugin-license";
import { defineConfig } from "vitest/config";

import { helpDocs } from "./build/help-docs";
import { pdfjsAssets } from "./build/pdfjs-assets";


const ALLOWED = ["MIT", "ISC", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0"];

// Compiled into the CSS, where rollup-plugin-license, which scans JS modules, cannot see it.
const CSS_ONLY = ["tailwindcss"];

function cssOnlyNotice(name: string): string {
  const dir = new URL(`./node_modules/${name}/`, import.meta.url);
  const pkg = JSON.parse(readFileSync(new URL("package.json", dir), "utf8"));
  if (!ALLOWED.includes(pkg.license)) {
    throw new Error(`${name} is compiled into the CSS under ${pkg.license}, outside the allowlist`);
  }
  return [
    `Name: ${pkg.name}`,
    `Version: ${pkg.version}`,
    `License: ${pkg.license}`,
    "Private: false",
    `Description: ${pkg.description}`,
    `Repository: ${pkg.repository.url}`,
    `Homepage: ${pkg.homepage}`,
    "License Text:",
    "===",
    "",
    readFileSync(new URL("LICENSE", dir), "utf8").trim(),
  ].join("\n");
}

export default defineConfig({
  // Relative, so the built page works wherever the server mounts it.
  base: "./",
  plugins: [
    vue(),
    tailwindcss(),
    helpDocs(fileURLToPath(new URL("..", import.meta.url))),
    pdfjsAssets(fileURLToPath(new URL(".", import.meta.url))),
    license({
      thirdParty: {
        allow: {
          test: `(${ALLOWED.join(" OR ")})`,
          failOnUnlicensed: true,
          failOnViolation: true,
        },
        output: {
          file: fileURLToPath(
            new URL("../assets/webapp/app/THIRD-PARTY-LICENSES.txt", import.meta.url),
          ),
          template: (dependencies) =>
            [...dependencies.map((d) => d.text()), ...CSS_ONLY.map(cssOnlyNotice)].join(
              "\n\n---\n\n",
            ),
        },
      },
    }),
  ],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  build: {
    outDir: "../assets/webapp/app",
    emptyOutDir: true,
    // build/bundle-size.ts walks it for the initial-JS budget.
    manifest: true,
    // nosniff refuses a worker whose type the server guesses wrong, and not
    // every Python serves .mjs as JavaScript: pdf.js's worker leaves as .js.
    rolldownOptions: { input: ["index.html", "setup.html"].map((page) => fileURLToPath(new URL(page, import.meta.url))), output: { assetFileNames: (asset) => (asset.names[0]?.endsWith(".mjs") ? "assets/[name]-[hash].js" : "assets/[name]-[hash][extname]") } },
  },
  test: {
    environment: "jsdom",
    // More workers than this starve each other on a wide host, and a file's first test times out; below it, vitest's default.
    maxWorkers: Math.min(16, Math.max(availableParallelism() - 1, 1)),
    include: ["tests/**/*.test.ts"],
    setupFiles: ["tests/setup.ts"],
    restoreMocks: true,
    unstubGlobals: true,
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,vue}", "scripts/**/*.{ts,mjs}", "build/**/*.{ts,mjs}"],
      exclude: ["src/api/generated/**", "src/**/*.d.ts"],
      // SonarQube resolves lcov paths from the repository root.
      reporter: ["text", ["lcov", { projectRoot: ".." }]],
      thresholds: { perFile: true, lines: 100, branches: 100, functions: 100, statements: 100 },
    },
  },
});
