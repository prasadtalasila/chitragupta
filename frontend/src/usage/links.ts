import type { RouteLocationRaw } from "vue-router";

import { draftUrl, reportAt } from "@/lib/draftUrls";

export type DossierFile = "evidence.md" | "rejected.md" | "retrieval.md";

export function draftLink(key: string, line: number, citekey: string, usage: string): RouteLocationRaw {
  return { path: draftUrl(key), query: { line: String(line), key: citekey, usage } };
}

export function draftOpen(key: string, usage: string, citekey?: string): RouteLocationRaw {
  return { path: draftUrl(key), query: citekey ? { key: citekey, usage } : { usage } };
}

export function dossierOpen(key: string, usage: string): RouteLocationRaw {
  return { path: draftUrl(key, "dossier"), query: { usage } };
}

export function checksOpen(key: string, usage: string): RouteLocationRaw {
  return reportAt(key, undefined, { usage });
}

export function dossierLink(key: string, file: DossierFile, citekey: string, usage: string, line?: number): RouteLocationRaw {
  const query: Record<string, string> = { key: citekey, usage };
  if (line !== undefined) query.line = String(line);
  return { path: draftUrl(key, "dossier", file), query };
}

export function reviewLink(key: string, kind: string, citekey: string, usage: string): RouteLocationRaw {
  return reportAt(key, kind, { key: citekey, usage });
}

// By name: a citekey may hold `#`, `?` or `%`, which a path written as text would cut or decode.
export function paperLink(citekey: string): RouteLocationRaw {
  return { name: "paper", params: { citekey } };
}

export function usageOf(citekey: string): RouteLocationRaw {
  return { path: "/corpus/usage", query: { paper: citekey, ask: "1" } };
}

export function topicsLink(label: string): RouteLocationRaw {
  return { path: "/corpus/topics/table", query: { sel: label } };
}
