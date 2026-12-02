import { fileURLToPath } from "node:url";

import type { Plugin } from "vite";

export const CURSOR_MODULE = fileURLToPath(new URL("../src/lib/splitterCursor.ts", import.meta.url));

const REGISTRY = /[\\/]reka-ui[\\/]dist[\\/]utils[\\/]registry\.js$/;

// Reka's Splitter sets its drag cursor by appending a <style> element, which style-src 'self'
// refuses. This points that one import at src/lib/splitterCursor.ts, so the CSP stays as it is.
export function rekaCursor(): Plugin {
  let redirected = false;
  return {
    name: "chitragupta:reka-cursor",
    enforce: "pre",
    resolveId(source, importer) {
      if (source !== "./style.js" || !importer || !REGISTRY.test(importer)) return null;
      redirected = true;
      return CURSOR_MODULE;
    },
    buildEnd(error) {
      if (error || redirected) return;
      this.error("reka-ui's splitter no longer imports its cursor from ./style.js; review build/reka-cursor.ts");
    },
  };
}
