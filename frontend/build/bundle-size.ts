import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { gzipSync } from "node:zlib";

export const BUDGET = 150_000;

export interface ManifestChunk {
  file: string;
  isEntry?: boolean;
  imports?: string[];
  dynamicImports?: string[];
}

export type Manifest = Record<string, ManifestChunk>;

export interface Measured {
  file: string;
  bytes: number;
}

function chunkOf(manifest: Manifest, key: string): ManifestChunk {
  const chunk = manifest[key];
  if (!chunk) throw new Error(`the manifest imports ${key} but holds no such chunk`);
  return chunk;
}

// What the page loads before it renders: each entry and its static imports, never a dynamic one.
export function initialFiles(manifest: Manifest): string[] {
  const seen = new Set<string>();
  const visit = (key: string): void => {
    if (seen.has(key)) return;
    seen.add(key);
    for (const next of chunkOf(manifest, key).imports ?? []) visit(next);
  };
  for (const [key, chunk] of Object.entries(manifest)) if (chunk.isEntry) visit(key);
  return [...seen].map((key) => chunkOf(manifest, key).file).sort();
}

export function report(measured: Measured[], budget = BUDGET): { ok: boolean; text: string } {
  const total = measured.reduce((sum, chunk) => sum + chunk.bytes, 0);
  const lines = measured.map((chunk) => `${chunk.bytes} B  ${chunk.file}`);
  lines.push(`Initial JS: ${total} B gzipped, budget ${budget} B.`);
  const ok = total <= budget;
  if (!ok) lines.push(`${total - budget} B over the budget.`);
  return { ok, text: lines.join("\n") };
}

export function check(outDir: string, budget = BUDGET): { ok: boolean; text: string } {
  const manifestFile = path.join(outDir, ".vite", "manifest.json");
  if (!existsSync(manifestFile)) {
    throw new Error(`${manifestFile} does not exist: run 'npm run build' in frontend/`);
  }
  const manifest = JSON.parse(readFileSync(manifestFile, "utf8")) as Manifest;
  const measured = initialFiles(manifest).map((file) => ({
    file,
    bytes: gzipSync(readFileSync(path.join(outDir, file)), { level: 9 }).length,
  }));
  return report(measured, budget);
}
