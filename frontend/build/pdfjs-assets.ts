import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import type { Plugin } from "vite";

import type { HelpFile } from "./help-docs";

// Fetched by pdf.js at run time from this origin. No .wasm: the page's CSP has
// no 'wasm-unsafe-eval', so PdfView passes useWasm: false and these JS
// decoders run instead. No cmaps or standard fonts: LuaLaTeX embeds every font.
const DECODERS = ["openjpeg_nowasm_fallback.js", "jbig2_nowasm_fallback.js", "LICENSE_OPENJPEG", "LICENSE_PDFJS_OPENJPEG", "LICENSE_JBIG2", "LICENSE_PDFJS_JBIG2"];

export function pdfjsFiles(frontend: string): HelpFile[] {
  const dist = path.join(frontend, "node_modules", "pdfjs-dist");
  const read = (dir: string, name: string): HelpFile => ({ fileName: `pdfjs/${dir}/${name}`, source: readFileSync(path.join(dist, dir, name)) });
  return [...DECODERS.map((name) => read("wasm", name)), ...readdirSync(path.join(dist, "iccs")).sort().map((name) => read("iccs", name))];
}

export function pdfjsAssets(frontend: string): Plugin {
  return {
    name: "chitragupta-pdfjs-assets",
    apply: "build",
    generateBundle() {
      for (const file of pdfjsFiles(frontend)) this.emitFile({ type: "asset", fileName: file.fileName, source: file.source });
    },
  };
}
