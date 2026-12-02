// @vitest-environment node
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { gzipSync } from "node:zlib";

import { afterEach, describe, expect, it } from "vitest";

import { BUDGET, check, initialFiles, type Manifest, report } from "../build/bundle-size";

const MANIFEST: Manifest = {
  "index.html": {
    file: "assets/index.js",
    isEntry: true,
    imports: ["_shared.js", "_vendor.js"],
    dynamicImports: ["src/views/Lazy.vue"],
  },
  "_vendor.js": { file: "assets/vendor.js", imports: ["_shared.js"] },
  "_shared.js": { file: "assets/shared.js" },
  "src/views/Lazy.vue": { file: "assets/Lazy.js", imports: ["_lazy-only.js", "_shared.js"] },
  "_lazy-only.js": { file: "assets/lazy-only.js" },
};

describe("initialFiles", () => {
  it("walks the entry's static imports once each and skips dynamic ones", () => {
    expect(initialFiles(MANIFEST)).toEqual([
      "assets/index.js",
      "assets/shared.js",
      "assets/vendor.js",
    ]);
  });

  it("refuses a manifest that names a chunk it does not hold", () => {
    const broken: Manifest = { "index.html": { file: "a.js", isEntry: true, imports: ["_gone.js"] } };
    expect(() => initialFiles(broken)).toThrow("_gone.js");
  });
});

describe("report", () => {
  it("passes at exactly the budget and lists each chunk and the total", () => {
    const result = report([
      { file: "assets/index.js", bytes: 149_000 },
      { file: "assets/shared.js", bytes: 1_000 },
    ]);
    expect(BUDGET).toBe(150_000);
    expect(result.ok).toBe(true);
    expect(result.text).toContain("149000 B  assets/index.js");
    expect(result.text).toContain("1000 B  assets/shared.js");
    expect(result.text).toContain("Initial JS: 150000 B gzipped, budget 150000 B.");
  });

  it("fails one byte over the budget and says by how much", () => {
    const result = report([{ file: "assets/index.js", bytes: 150_001 }]);
    expect(result.ok).toBe(false);
    expect(result.text).toContain("1 B over the budget");
  });

  it("takes a budget of its own", () => {
    expect(report([{ file: "a.js", bytes: 11 }], 10).ok).toBe(false);
  });
});

describe("check", () => {
  let dir = "";

  afterEach(() => {
    if (dir) rmSync(dir, { recursive: true, force: true });
  });

  function build(manifest: Manifest, files: Record<string, string>): string {
    dir = mkdtempSync(path.join(tmpdir(), "bundle-size-"));
    mkdirSync(path.join(dir, ".vite"));
    mkdirSync(path.join(dir, "assets"));
    writeFileSync(path.join(dir, ".vite", "manifest.json"), JSON.stringify(manifest));
    for (const [name, text] of Object.entries(files)) writeFileSync(path.join(dir, name), text);
    return dir;
  }

  it("gzips each initial chunk at level 9 from the build's manifest", () => {
    const entry = "export const a = 1;\n".repeat(40);
    const shared = "export const b = 2;\n";
    const out = build(
      { "index.html": { file: "assets/index.js", isEntry: true, imports: ["_s.js"] }, "_s.js": { file: "assets/s.js" } },
      { "assets/index.js": entry, "assets/s.js": shared },
    );
    const expected =
      gzipSync(Buffer.from(entry), { level: 9 }).length +
      gzipSync(Buffer.from(shared), { level: 9 }).length;
    const result = check(out);
    expect(result.ok).toBe(true);
    expect(result.text).toContain(`Initial JS: ${expected} B gzipped`);
  });

  it("fails when the gzipped total exceeds the budget", () => {
    const out = build(
      { "index.html": { file: "assets/index.js", isEntry: true } },
      { "assets/index.js": "x" },
    );
    expect(check(out, 5).ok).toBe(false);
  });

  it("says to build first when the manifest is missing", () => {
    dir = mkdtempSync(path.join(tmpdir(), "bundle-size-"));
    expect(() => check(dir)).toThrow("npm run build");
  });
});
