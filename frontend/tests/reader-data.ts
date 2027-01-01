import type { Settled } from "@/cards/reader/labels";
import type { MarkedPayload, ReaderFinding, ReaderPayload, ReaderState } from "@/api/generated/review/reader";
import type { CardRow } from "@/api/profile";

import { DRAFT, OPENED, spanOf } from "./sources-data";
import { TEXT } from "./uncited-data";

const [HOUR, NOW] = [3_600_000, Date.now()];
export const hoursAgo = (hours: number) => new Date(NOW - hours * HOUR).toISOString();

export function finding(id: string, fields: Partial<ReaderFinding> = {}): ReaderFinding {
  const place = fields.place ?? "A twin is only as trustworthy as its last synchronisation.";
  const span = spanOf(place, TEXT);
  return { id, kind: "wording", card: "mine", section: null, nth: null, line: span.from_line, span, place, quote: place, term: null, sense: null, rule: null, why: "New to this reader.", fix: "as its last update", ...fields };
}

export const DISMISSED: Settled = { how: "dismissed", by: null, title: null, draft: null };
export const KNOWN: Settled = { how: "known", by: "draft", title: null, draft: null };
export const SINCE: Settled = { how: "known", by: "chapter", title: "What a twin is", draft: "content/drafts/book/ch-one.md" };
export const ON_CARD: Settled = { how: "known", by: "card", title: null, draft: null };

export const TERM = finding("aaaa", { term: "synchronisation", rule: "Explain at first use: synchronisation" });
export const LOOSE = finding("bbbb", { place: "Trust is behavioural as much as technical.", why: "Which trust is meant?", fix: "An operator's trust is behavioural" });
export const WRONG = finding("cccc", { kind: "correction", place: "of forty deployments, twenty-eight systems described as twins were, by", quote: "twenty-eight systems", why: "28 of 43 is not 28 of 40.", fix: "twenty-eight of the forty-three systems" });
export const FINDINGS = [TERM, LOOSE, WRONG];

export const state = (card: string, fields: Partial<ReaderState> = {}): ReaderState => ({ card, stale: false, why: null, read: hoursAgo(2), latest: fields.read === undefined ? hoursAgo(2) : fields.read, ...fields });
export const part = (card: string, fields: Partial<ReaderPayload["parts"][number]> = {}): ReaderPayload["parts"][number] => ({ card, section: null, nth: null, draft: "0123456789ab", basis: { text: "t", free: [], remind: [], explain: ["synchronisation"] }, taught: {}, ...fields });

export function reading(fields: Partial<ReaderPayload> = {}): ReaderPayload {
  return {
    notice: "n",
    aid: "reader",
    verb: "review reader",
    draft: DRAFT,
    command: "python -m chitragupta.review reader x",
    version: "1",
    view: "report",
    parts: [part("mine")],
    findings: FINDINGS,
    glossary: [],
    states: [state("mine")],
    settled: {},
    gone: [],
    fingerprint: OPENED,
    dropped: [],
    found: null,
    replaced: null,
    written: {},
    notes: [],
    ...fields,
  };
}

// The report once a word is marked.
export function marked(changed = true): MarkedPayload {
  const { notice, aid, verb, draft, command, version, parts, findings, glossary, states, settled, gone, fingerprint, notes } = reading();
  const standing = { notice, aid, verb, draft, command, version, parts, findings, glossary, states, settled, gone, fingerprint, notes };
  return { ...standing, view: "marked", marked: { card: "mine", term: "synchronisation", knows: true, changed } };
}

// The same report as another card's reader left it.
export const readAs = (card: string, fields: Partial<ReaderPayload> = {}): ReaderPayload =>
  reading({ parts: [part(card)], states: [state(card)], findings: FINDINGS.map((one) => ({ ...one, card })), ...fields });

export const LINE = { term: "event log", definition: "a record of each change, in order", unit: "ch-data", title: "Data", sentence: "An event log keeps each change." };

export const cardRow = (name: string, title: string, fields: Partial<CardRow> = {}): CardRow => ({ name, title, reader: "An engineer.", sample: false, hides_sample: false, problems: 0, ...fields });
export const cardList = (cards: readonly CardRow[]) => ({ verb: "profile card list", command: "c", version: "1", cards, notes: [] });
export const CARD_ROWS = [cardRow("ece", "ECE", { sample: true }), cardRow("mine", "ECE + ME"), cardRow("broken", "Broken", { problems: 2 })];
