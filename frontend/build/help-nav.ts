import { parse } from "yaml";

import type { HelpEntry } from "../src/help/contents";

export interface NavPage {
  path: string;
  slug: string;
}

export function slugOf(file: string): string {
  return file
    .replace(/^docs\//, "")
    .replace(/\.md$/, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-");
}

function unexpected(item: unknown): never {
  throw new Error(`mkdocs.yml: an unexpected nav entry: ${JSON.stringify(item)}`);
}

function titledValue(item: unknown): [string, unknown] {
  const pairs = item !== null && typeof item === "object" && !Array.isArray(item) ? Object.entries(item) : [];
  return pairs.length === 1 ? (pairs[0] as [string, unknown]) : unexpected(item);
}

// The docs site's own page list, so the Help sheet and the site cannot disagree.
export function readNav(yamlText: string): { entries: HelpEntry[]; pages: NavPage[] } {
  // mkdocs.yml carries Python tags (!!python/name:...) that only MkDocs resolves; they stay strings.
  const nav = (parse(yamlText, { logLevel: "error" }) as { nav?: unknown }).nav;
  if (!Array.isArray(nav)) throw new Error("mkdocs.yml has no nav list");
  const pages: NavPage[] = [];
  const bySlug = new Map<string, string>();
  const walk = (items: unknown[]): HelpEntry[] =>
    items.map((item) => {
      const [title, value] = titledValue(item);
      if (Array.isArray(value)) return { title, children: walk(value) };
      const path = typeof value === "string" && value.endsWith(".md") ? value : unexpected(item);
      const slug = slugOf(path);
      if (bySlug.has(slug)) throw new Error(`mkdocs.yml: two pages share the slug ${slug}: ${bySlug.get(slug)}, ${path}`);
      bySlug.set(slug, path);
      pages.push({ path, slug });
      return { title, slug };
    });
  return { entries: walk(nav), pages };
}

export const WEBAPP_SECTION = "In the webapp";

// Help opens on the webapp's own pages; the docs site keeps its nav order.
export function webappFirst(entries: readonly HelpEntry[]): HelpEntry[] {
  const first = entries.filter((entry) => entry.title === WEBAPP_SECTION && "children" in entry);
  return [...first, ...entries.filter((entry) => !first.includes(entry))];
}
