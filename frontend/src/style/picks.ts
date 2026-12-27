import type { CollectionEntry } from "@/api/generated/corpus/ledger";
import type { StyleChosen } from "@/api/generated/draft/dossier/style";

// One choice of papers to write like. `spec`: what names the collection to the server. `slug`: none once the corpus
// has no single collection of the name.
export type Pick = { kind: "collection"; slug: string | null; name: string; spec: string } | { kind: "paper"; citekey: string };

// The server takes no more in one request.
export const MOST = 64;

export const NO_PICKS = "Learning the style needs papers: choose a collection or a paper";

export function tooMany(picks: readonly Pick[]): string | null {
  return picks.length > MOST ? `At most ${MOST} choices can be measured together: remove ${picks.length - MOST}.` : null;
}

const spec = (name: string) => `collection "${name}"`;

// As the core compares two names.
const folded = (name: string) => name.trim().replace(/\s+/g, " ").replace(/ ?\/ ?/g, "/").toLowerCase().toUpperCase().toLowerCase();

// By its name, which the confirmation and style.md then show, unless that would find another collection, or none.
export function pickOf(entry: CollectionEntry, entries: readonly CollectionEntry[]): Pick {
  const { slug, display } = entry;
  const taken = entries.some((other) => other.slug !== slug && (folded(other.display) === folded(display) || other.slug === display.trim()));
  return { kind: "collection", slug, name: display, spec: spec(taken || /["\r\n]/.test(display) ? slug : display) };
}

export function picksOf(chosen: StyleChosen | null): Pick[] {
  if (!chosen) return [];
  return [...chosen.collections.map(({ name, slug }) => ({ kind: "collection" as const, slug, name, spec: spec(name) })), ...(chosen.papers ?? []).map((citekey) => ({ kind: "paper" as const, citekey }))];
}

export function specsOf(picks: readonly Pick[]): string[] {
  return picks.map((pick) => (pick.kind === "collection" ? pick.spec : pick.citekey));
}

export function idOf(pick: Pick): string {
  return pick.kind === "collection" ? `collection:${pick.slug ?? pick.name}` : `paper:${pick.citekey}`;
}
