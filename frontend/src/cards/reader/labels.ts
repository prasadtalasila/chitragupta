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

export function knownSays(terms: readonly string[], title: string): string {
  return `${terms.map((term) => `“${term}”`).join(" and ")} ${terms.length > 1 ? "are" : "is"} under Use freely on ${title}`;
}

// A number is right or wrong for every reader; wording is one reader's.
export function dismissedFor(kind: ReaderFinding["kind"], title: string): string {
  return `for ${kind === "correction" ? "every reader" : title} until this sentence changes`;
}

export function settledSays(how: Settled, finding: ReaderFinding, title: string): string {
  return how === "known" ? knownSays([finding.term!], title) : `dismissed ${dismissedFor(finding.kind, title)}`;
}
