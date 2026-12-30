import type { Run } from "@/workspace/catalogue";

export interface Check {
  aid: string;
  label: string;
  asks: string;
  // The heading of its findings' own words.
  finds: string;
  // Files its report, with the CLI's defaults; null where only an agent can.
  run: Run | null;
  // Why it is not among those run together.
  left?: string;
}

export const QUESTIONS: readonly { asks: string; checks: readonly Check[] }[] = [
  {
    asks: "Do the sources hold?",
    checks: [
      { aid: "provenance", label: "Provenance", asks: "Which passage in the source supports each citation?", finds: "Sentence", run: "POST /api/review/provenance" },
      { aid: "support", label: "Support", asks: "Does the source really say what the sentence claims?", finds: "Sentence", run: "POST /api/review/support/write" },
      { aid: "quotation", label: "Quotation", asks: "Is each quote really in the source it cites?", finds: "Quote", run: "POST /api/review/quotation/write" },
      { aid: "coverage", label: "Coverage", asks: "Did your searches find papers the draft leaves out?", finds: "Paper", run: "POST /api/review/coverage/write" },
    ],
  },
  {
    asks: "Is the wording mine?",
    checks: [{ aid: "verbatim", label: "Verbatim", asks: "Is any wording copied from a paper?", finds: "Words", run: "POST /api/review/verbatim/scan/write" }],
  },
  {
    asks: "Is the argument supported?",
    checks: [
      { aid: "uncited", label: "Uncited", asks: "Which sentences cite nothing? Some need no source, such as your own transitions.", finds: "Sentence", run: "POST /api/review/uncited/write" },
      { aid: "synthesis", label: "Synthesis", asks: "Which paragraphs rest on one paper?", finds: "Finding", run: "POST /api/review/synthesis/write" },
    ],
  },
  {
    asks: "Can this reader follow it?",
    checks: [
      {
        aid: "reader",
        label: "Reader",
        asks: "What can the draft's reader, or the one on a card, not follow, and what looks wrong to them? An agent reads the draft as that reader.",
        finds: "Quote",
        run: null,
        left: "Not among those run: an agent does the reading, when you ask for one.",
      },
    ],
  },
  {
    asks: "Who wrote it?",
    checks: [{ aid: "authorship", label: "Authorship", asks: "Which words are yours, a co-author's or an agent's?", finds: "Author", run: "POST /api/review/authorship/write" }],
  },
  {
    asks: "This kind of document",
    checks: [
      { aid: "digest", label: "Digest", asks: "Is this digest in the papers' own words, and does it say where each came from?", finds: "Sentence", run: "POST /api/review/digest" },
      { aid: "union", label: "Union", asks: "Did every paper the chapters cite reach the book?", finds: "Finding", run: "POST /api/review/union/write" },
    ],
  },
];

const LISTED = QUESTIONS.flatMap((group) => group.checks);

// On the Figures page, and not among the checks of the text.
export const FIGURE: Check = { aid: "figure", label: "Layout check", asks: "Do boxes overlap, do labels run long, or does an arrowhead sit in the middle of a line?", finds: "Figure", run: "POST /api/review/figure/write" };

// A report kind no check has: its word, capitalised.
export function kindLabel(kind: string): string {
  return kind.charAt(0).toUpperCase() + kind.slice(1);
}

// Why no other check can start: `aid` runs, alone or as one of several.
export function waitFor(aid: string, several: boolean): string {
  return several ? "Wait for the checks to finish, or stop them." : `Wait for ${checkOf(aid)?.label ?? kindLabel(aid)} to finish.`;
}

export function checkOf(aid: string): Check | undefined {
  return [...LISTED, FIGURE].find((each) => each.aid === aid);
}

export function listed(aid: string): boolean {
  return LISTED.some((each) => each.aid === aid);
}
