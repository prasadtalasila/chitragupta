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

const LONGEST = 40;

// What a finding is about, in a few of its own words.
function about({ term, quote }: ReaderFinding): string {
  const words = (term ?? quote).replace(/\s+/g, " ");
  return words.length > LONGEST ? `${words.slice(0, LONGEST).replace(/\s+\S*$/, "")}…` : words;
}

export function settledSays(how: Settled, finding: ReaderFinding, title: string): string {
  if (how === "known") return `${named([finding.term!])} under Use freely on ${title}`;
  return `“${about(finding)}” dismissed for ${readerOf(finding.kind, title)} until this sentence changes`;
}
