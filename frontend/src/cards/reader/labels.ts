import type { ReaderFinding, ReaderPayload, ReaderState } from "@/api/generated/review/reader";
import { shortAge } from "@/cards/sources/labels";

export type Settled = ReaderPayload["settled"][string];

export const STALE: Readonly<Record<NonNullable<ReaderState["why"]>, string>> = {
  "card gone": "its card is gone",
  "card unreadable": "its card cannot be used",
  draft: "the draft changed since",
  card: "the card changed since",
  "earlier chapters": "what the earlier chapters teach changed since",
};

export const aged = ({ read }: ReaderState) => (read === null ? "age unknown" : `${shortAge(read, Date.now())} ago`);

export function partSays({ section, alone }: ReaderPayload["parts"][number]): string {
  return `${section === null ? "the whole draft" : `the section ${section}`}${alone ? ", by itself" : ""}`;
}

export function named(terms: readonly string[]): string {
  return `${terms.map((term) => `“${term}”`).join(" and ")} ${terms.length > 1 ? "are" : "is"}`;
}

// A number is right or wrong for every reader; wording is one reader's.
export const readerOf = (kind: ReaderFinding["kind"], title: string) => (kind === "correction" ? "every reader" : title);

// A settled row has two lines of the narrowest panel, which also cuts what a long card title leaves over.
const LONGEST = 24;

function cut(words: string): string {
  const line = words.replace(/\s+/g, " ");
  return line.length > LONGEST ? `${line.slice(0, LONGEST).replace(/\s+\S*$/, "")}…` : line;
}

// The row's words; its detail says the whole, with settledWhole.
export function settledSays(how: Settled, { term, quote, kind }: ReaderFinding, title: string): string {
  return how === "known" ? `${named([cut(term!)])} under Use freely` : `“${cut(term ?? quote)}” dismissed for ${kind === "correction" ? "all" : title}`;
}

export function settledWhole(how: Settled, { term, kind }: ReaderFinding, title: string): string {
  return how === "known" ? `${named([term!])} under Use freely on ${title}.` : `Dismissed for ${readerOf(kind, title)} until this sentence changes.`;
}
