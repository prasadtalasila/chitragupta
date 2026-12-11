import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it, vi } from "vitest";

import { pdfjsAssets, pdfjsFiles } from "../build/pdfjs-assets";

const FRONTEND = path.resolve(__dirname, "..");

describe("pdf.js's own files in the build", () => {
  it("carries the JS image decoders, their licences and the colour profiles under pdfjs/, and nothing WebAssembly", () => {
    const names = pdfjsFiles(FRONTEND).map((file) => file.fileName);
    expect(names).toContain("pdfjs/wasm/openjpeg_nowasm_fallback.js");
    expect(names).toContain("pdfjs/wasm/jbig2_nowasm_fallback.js");
    expect(names).toContain("pdfjs/wasm/LICENSE_OPENJPEG");
    expect(names).toContain("pdfjs/wasm/LICENSE_JBIG2");
    expect(names.some((name) => name.startsWith("pdfjs/iccs/") && name.endsWith(".icc"))).toBe(true);
    expect(names.some((name) => name.endsWith(".wasm"))).toBe(false);
    const decoder = pdfjsFiles(FRONTEND).find((file) => file.fileName === "pdfjs/wasm/jbig2_nowasm_fallback.js")!;
    expect(decoder.source).toEqual(readFileSync(path.join(FRONTEND, "node_modules/pdfjs-dist/wasm/jbig2_nowasm_fallback.js")));
  });

  it("emits each one as an asset of the build", () => {
    const plugin = pdfjsAssets(FRONTEND);
    const emitFile = vi.fn();
    expect(plugin.apply).toBe("build");
    (plugin.generateBundle as (this: unknown) => void).call({ emitFile });
    expect(emitFile).toHaveBeenCalledTimes(pdfjsFiles(FRONTEND).length);
    expect(emitFile).toHaveBeenCalledWith(expect.objectContaining({ type: "asset", fileName: "pdfjs/wasm/openjpeg_nowasm_fallback.js" }));
  });
});
