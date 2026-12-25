import type { SourceCard, SourcePassage, SourceSupport } from "@/api/generated/review/sources";

import type { SourceState } from "./context";

export const CHECK = "Same words, different claim: read the passage before trusting this citation.";

export const TONES: Record<SourceState, string> = {
  "no support": "border-destructive text-destructive border",
  check: "bg-rejected text-rejected-foreground",
  weak: "bg-rejected text-rejected-foreground",
  edited: "bg-muted text-foreground",
  unchecked: "bg-muted text-foreground",
  supported: "bg-kept text-kept-foreground",
  accepted: "bg-muted text-foreground",
};

export const stateText = (state: SourceState) => (state === "unchecked" ? "not checked yet" : state);

export const FLAGGED: readonly SourceState[] = ["weak", "no support", "check"];

const score = (support: SourceSupport) => support.score!.toFixed(2);

const unreadable = (note: string) => `The source cannot be read: ${note}.`;
const NO_WORDS = "No passage in this paper shares the sentence's key words";
const CHANGED = "This sentence changed since the last check: no passage is matched to it.";
const FROM_START = "Showing the paper from its start.";
// Read view has no unsaved text to save.
const noCard = (read: boolean) => (read ? "Not checked yet." : "Not checked yet: save to check this citation.");

// What the card says of the passage, when it shows no quotation; null when it shows one.
export function passageSays(card: SourceCard): string | null {
  const passage = card.passage;
  if (card.note) return `${unreadable(card.note)} See source opens the whole paper.`;
  if (passage === null) return `${NO_WORDS}, so See source opens the paper at its start.`;
  if (passage.digest === null) return `p. ${passage.page}: a whole page, not a passage that can be quoted.`;
  if (passage.index === null) return "The paper was re-parsed; this passage is no longer in it.";
  return null;
}

// Why the overlay has nothing to open the paper at; null when it has a passage or a page.
export function startReason(card: SourceCard): string | null {
  const why = () => {
    if (card.note) return unreadable(card.note);
    if (card.passage) return null;
    if (card.state === "unchecked") return "Not checked yet: no passage is matched to this sentence.";
    if (card.state === "edited") return CHANGED;
    return `${NO_WORDS}.`;
  };
  const said = why();
  return said && `${said} ${FROM_START}`;
}

// What the preview at a citekey says of its evidence: the passage itself, or why there is none. `card`: null when no
// one card is meant. `edited`: what its card says while its sentence is edited. `known`: the ledger holds the key.
export function previewSays(card: SourceCard | null, state: SourceState | null, known: boolean, edited: string, read: boolean): string {
  if (!known) return "Not a parsed paper in your corpus.";
  if (card?.note) return unreadable(card.note);
  if (state === "edited") return edited;
  if (!card) return noCard(read);
  if (state === "unchecked") return "Not checked yet.";
  if (!card.passage) return `${NO_WORDS}.`;
  return passageSays(card) ?? card.passage.text!;
}

// Why a paper opened with no card's evidence starts at its beginning: `edited`, its card's sentence is.
export const bareReason = (edited: boolean, read: boolean) => `${edited ? CHANGED : noCard(read)} ${FROM_START}`;

export function quoted(passage: SourcePassage): string {
  return `p. ${passage.page} · “${passage.text}”`;
}

// The entailment pill: a bare number, and the page when it was scored on another passage.
export function entailment(support: SourceSupport | null): string {
  if (support === null) return "support not run";
  if (support.stale) return "support not run since this sentence changed";
  if (support.score === null) return "not scored: no readable passage";
  if (!support.passage_known) return `entailment ${score(support)} · passage not recorded`;
  return support.passage ? `entailment ${score(support)} · p. ${support.passage.page}` : `entailment ${score(support)}`;
}

export function supportSays(support: SourceSupport | null): string | null {
  if (support === null || support.stale || support.score === null) return null;
  if (!support.passage_known) return `The support report does not record which passage its ${score(support)} is for. Run support again to see.`;
  if (!support.passage) return null;
  return `The ${score(support)} is for a different passage, on p. ${support.passage.page}, which the entailment model chose.`;
}

export function ageOf(modified: string, now: number): string {
  const minutes = Math.max(0, Math.round((now - Date.parse(modified)) / 60_000));
  if (minutes < 60) return `${minutes} min old`;
  if (minutes < 24 * 60) return `${Math.round(minutes / 60)} h old`;
  const days = Math.round(minutes / (24 * 60));
  return days === 1 ? "1 day old" : `${days} days old`;
}

// The age in a status dot: "2 d", "3 h", "5 min".
export function shortAge(modified: string, now: number): string {
  return ageOf(modified, now).replace(/ old$/, "").replace(/ days?$/, " d");
}

export function took(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const rest = Math.round(seconds - minutes * 60);
  return minutes ? `${minutes} min ${rest} s` : `${rest} s`;
}
