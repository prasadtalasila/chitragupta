import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

import type { Plugin } from "vite";

import type { HelpEntry } from "../src/help/contents";
import { type Anchor, assertClean, convert, linkedDocuments } from "./help-markdown";
import { type NavPage, readNav, slugOf, webappFirst } from "./help-nav";

// Set from the first measurement (fact R6 of plans/1336-shell-agent-pane.md), with room to grow.
export const HELP_CAP = 7_500_000;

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

function freeSlug(file: string, taken: ReadonlyMap<string, string>): string {
  const short = slugOf(file);
  if (!taken.has(short)) return short;
  const long = file.toLowerCase().replace(/\.md$/, "").replace(/[^a-z0-9]+/g, "-");
  if (taken.has(long)) throw new Error(`two documents share the slug ${long}: ${taken.get(long)}, ${file}`);
  return long;
}

// Every document a page links to, and every one those link to, gets a page of its own.
function linkedPages(root: string, pages: readonly NavPage[], text: (file: string) => string): NavPage[] {
  const known = new Set(pages.map((page) => page.path));
  const taken = new Map(pages.map((page) => [page.slug, page.path]));
  const found: NavPage[] = [];
  const queue = [...known];
  for (const from of queue) {
    for (const file of linkedDocuments(text(from), from).filter((linked) => !known.has(linked))) {
      if (!existsSync(path.join(root, ...file.split("/")))) {
        throw new Error(`${from} links to ${file}, which the repository does not hold`);
      }
      const slug = freeSlug(file, taken);
      known.add(file);
      taken.set(slug, file);
      found.push({ path: file, slug });
      queue.push(file);
    }
  }
  return found.sort((a, b) => (a.path < b.path ? -1 : 1));
}

function assertAnchors(anchors: readonly Anchor[], html: ReadonlyMap<string, string>): void {
  const broken = anchors
    .filter(({ slug, at }) => at !== "" && !html.get(slug)?.includes(`id="help-${at}"`))
    .map(({ from, slug, at }) => `${from} -> ${slug}#${at}`)
    .sort();
  if (broken.length) throw new Error(`links to headings that do not exist: ${broken.join("; ")}`);
}

function contentsOf(entries: HelpEntry[], others: readonly NavPage[]): HelpEntry[] {
  if (!others.length) return entries;
  return [...entries, { title: "Other documents", children: others.map((page) => ({ title: page.path, slug: page.slug })) }];
}

// The docs site's pages, and every document they link to, as HTML fragments with the images they show.
export function buildHelp(root: string, cap = HELP_CAP): HelpFile[] {
  const { entries, pages } = readNav(read(root, "mkdocs.yml").toString("utf8"));
  const texts = new Map<string, string>();
  const text = (file: string) => texts.get(file) ?? texts.set(file, read(root, file).toString("utf8")).get(file)!;
  const others = linkedPages(root, pages, text);
  const all = [...pages, ...others];
  const slugs = new Map(all.map((page) => [page.path, page.slug]));
  const version = versionOf(read(root, "pyproject.toml").toString("utf8"));
  const assets = new Set<string>();
  const anchors: Anchor[] = [];
  const html = new Map<string, string>();
  const files: HelpFile[] = [{ fileName: "help/index.json", source: JSON.stringify(contentsOf(webappFirst(entries), others)) }];
  for (const page of all) {
    const converted = convert(text(page.path), { ...page, slugs, version });
    assertClean(page.slug, converted.html);
    converted.assets.forEach((asset) => assets.add(asset));
    anchors.push(...converted.anchors);
    html.set(page.slug, converted.html);
    files.push({ fileName: `help/${page.slug}.html`, source: converted.html });
  }
  assertAnchors(anchors, html);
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
