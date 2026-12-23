import type { LocationQuery, LocationQueryRaw } from "vue-router";

export type QueryMode = "keyword" | "semantic";
export type QueryTab = "new" | "saved";

// What is asked; `collection` is a slug, or null for the whole corpus.
export interface Asked {
  q: string;
  mode: QueryMode;
  collection: string | null;
}

export interface QueryUrl extends Asked {
  tab: QueryTab;
  saved: string | null;
}

export function queryOf(typed: string): string {
  return typed.split(/\s+/).filter(Boolean).join(" ");
}

export function parseQueryUrl(query: LocationQuery): QueryUrl {
  const text = (name: string): string => (typeof query[name] === "string" ? (query[name] as string) : "");
  return { q: text("q"), mode: text("mode") === "semantic" ? "semantic" : "keyword", collection: text("collection") || null, tab: text("tab") === "saved" ? "saved" : "new", saved: text("saved") || null };
}

export function toQueryUrl({ q, mode, collection, tab, saved }: QueryUrl): LocationQueryRaw {
  return { ...(q && { q }), ...(mode === "semantic" && { mode }), ...(collection && { collection }), ...(tab === "saved" && { tab }), ...(saved && { saved }) };
}
