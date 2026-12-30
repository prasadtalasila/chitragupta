import type { ClaimSpan } from "@/editor/tracked";

import type { Claim } from "./types";

// Where the cards' sentences are in the text a view shows: the editor's, or Read view's, which hands Rephrase to Edit.
// Each card type's rows are its own, under its name.
export interface Spans {
  track(owner: string, rows: readonly { id: string; line: number; span: ClaimSpan | null; taken?: boolean }[]): void;
  unsaved(owner: string, id: string): boolean;
  saved(owner: string, id: string): boolean;
  // False when the view no longer holds the sentence; Read view, which hands it on, cannot tell.
  selectClaim(owner: string, id: string): boolean | void;
  // Absent in Read view, which has no buffer to change.
  replaceClaim?(owner: string, id: string, match: string, text: string): boolean;
}

// One view of the draft's cards. `saves` moves on each save of the draft, `reads` each time the view holds the file
// on disk again. `claim`: a card Read view's Rephrase asked Edit view to select, once its cards are placed;
// `claimed` says it was taken. `eager`: the view is in sight and starts a check when the report is not current; one
// out of sight only reads.
export interface CardSource {
  draft: string;
  editor: Spans | null;
  revision: number;
  saves: number;
  reads: number;
  enabled: boolean;
  // The fingerprint of the text the view last read from or saved to disk.
  expect: string;
  claim?: Claim | null;
  claimed?: () => void;
  eager: boolean;
}

interface Found<C> {
  fingerprint: string;
  cards: readonly C[];
}

// Each view places the cards against its own text: spans read from other text are placed nowhere, and every card
// is edited until they agree.
export function place<C extends { line: number; span: ClaimSpan | null }>(view: Pick<CardSource, "editor" | "expect">, owner: string, keyOf: (card: C) => string, found: Found<C>): void {
  const same = found.fingerprint === view.expect;
  view.editor?.track(owner, found.cards.map((card) => ({ id: keyOf(card), line: card.line, span: same ? card.span : null })));
}
