import type { ReaderFinding, ReaderPayload, ReaderState } from "@/api/generated/review/reader";
import { shortAge } from "@/cards/sources/labels";

export type Settled = ReaderPayload["settled"][string];

export const IN_ANOTHER_SENSE = "The reader knows this word in another sense.";

export const STALE: Readonly<Record<NonNullable<ReaderState["why"]>, string>> = {
  "card gone": "its card is gone",
  "card unreadable": "its card cannot be used",
  draft: "the draft changed since",
  card: "the card changed since",
  reader: "the draft's reader changed since",
  "earlier chapters": "what the earlier chapters teach changed since",
};

export const aged = ({ read }: ReaderState) => (read === null ? "age unknown" : `${shortAge(read, Date.now())} ago`);

export function partSays({ section, alone }: ReaderPayload["parts"][number]): string {
  return `${section === null ? "the whole draft" : `the section ${section}`}${alone ? ", by itself" : ""}`;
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
export function settledSays(why: Settled, { term, quote, kind }: ReaderFinding, reader: string): string {
  const about = `“${cut(term ?? quote)}”`;
  if (why.by === "draft") return `${about} known in this draft`;
  if (why.by === "chapter") return `${about} known since ${cut(why.title!)}`;
  if (why.by === "card") return `${about} under Use freely`;
  return `${about} dismissed for ${kind === "correction" ? "all" : reader}`;
}

export function settledWhole(why: Settled, { term, kind }: ReaderFinding, reader: string): string {
  if (why.by === "draft") return `“${term}” is among the words this draft says ${reader} knows.`;
  if (why.by === "chapter") return `Known since ${why.title}.`;
  if (why.by === "card") return `“${term}” is under Use freely on the card ${reader}.`;
  return `Dismissed for ${readerOf(kind, reader)} until this sentence changes.`;
}
