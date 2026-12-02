import { readFileSync } from "node:fs";
import path from "node:path";

import type { Plugin } from "vite";

import { assertClean, convert } from "./help-markdown";
import { readNav } from "./help-nav";

// Set from the first measurement (fact R6 of plans/1336-shell-agent-pane.md), with room to grow.
export const HELP_CAP = 7_000_000;

export interface HelpFile {
  fileName: string;
  source: string | Uint8Array;
}

function sizeOf(files: readonly HelpFile[]): number {
  return files.reduce((sum, file) => sum + Buffer.byteLength(file.source), 0);
}

export function sizeLine(files: readonly HelpFile[], cap = HELP_CAP): string {
  return `Help: ${files.length} files, ${sizeOf(files)} B, cap ${cap} B.`;
}

function read(root: string, file: string): Buffer {
  return readFileSync(path.join(root, ...file.split("/")));
}

function versionOf(pyproject: string): string {
  const table = /^\[project\]\s*$([\s\S]*?)(?=^\[|(?![\s\S]))/m.exec(pyproject)?.[1] ?? "";
  const version = /^version\s*=\s*"([^"]+)"/m.exec(table)?.[1];
  if (version === undefined) throw new Error("pyproject.toml names no version in [project]");
  return version;
}

// The docs site's pages as HTML fragments, with the images they show, for the Help sheet to fetch.
export function buildHelp(root: string, cap = HELP_CAP): HelpFile[] {
  const { entries, pages } = readNav(read(root, "mkdocs.yml").toString("utf8"));
  const slugs = new Map(pages.map((page) => [page.path, page.slug]));
  const version = versionOf(read(root, "pyproject.toml").toString("utf8"));
  const assets = new Set<string>();
  const files: HelpFile[] = [{ fileName: "help/index.json", source: JSON.stringify(entries) }];
  for (const page of pages) {
    const { html, assets: shown } = convert(read(root, page.path).toString("utf8"), { ...page, slugs, version });
    assertClean(page.slug, html);
    shown.forEach((asset) => assets.add(asset));
    files.push({ fileName: `help/${page.slug}.html`, source: html });
  }
  for (const asset of [...assets].sort()) files.push({ fileName: `help/${asset}`, source: read(root, asset) });
  const size = sizeOf(files);
  if (size > cap) throw new Error(`help/ holds ${size} B, over its cap of ${cap} B`);
  return files;
}

export function helpDocs(root: string): Plugin {
  return {
    name: "chitragupta-help-docs",
    apply: "build",
    generateBundle() {
      const files = buildHelp(root);
      for (const file of files) this.emitFile({ type: "asset", fileName: file.fileName, source: file.source });
      console.log(sizeLine(files));
    },
  };
}
