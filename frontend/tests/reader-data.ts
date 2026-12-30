import type { ReaderFinding, ReaderPayload, ReaderState } from "@/api/generated/review/reader";
import type { CardRow } from "@/api/profile";

import { DRAFT, OPENED, spanOf } from "./sources-data";
import { TEXT } from "./uncited-data";

const [HOUR, NOW] = [3_600_000, Date.now()];
export const hoursAgo = (hours: number) => new Date(NOW - hours * HOUR).toISOString();

export function finding(id: string, fields: Partial<ReaderFinding> = {}): ReaderFinding {
  const place = fields.place ?? "A twin is only as trustworthy as its last synchronisation.";
  const span = spanOf(place, TEXT);
  return { id, kind: "wording", card: "mine", section: null, nth: null, line: span.from_line, span, place, quote: place, term: null, rule: null, why: "New to this reader.", fix: "as its last update", ...fields };
}

export const TERM = finding("aaaa", { term: "synchronisation", rule: "Explain at first use: synchronisation" });
export const LOOSE = finding("bbbb", { place: "Trust is behavioural as much as technical.", why: "Which trust is meant?", fix: "An operator's trust is behavioural" });
export const WRONG = finding("cccc", { kind: "correction", place: "of forty deployments, twenty-eight systems described as twins were, by", quote: "twenty-eight systems", why: "28 of 43 is not 28 of 40.", fix: "twenty-eight of the forty-three systems" });
export const FINDINGS = [TERM, LOOSE, WRONG];

export const state = (card: string, fields: Partial<ReaderState> = {}): ReaderState => ({ card, stale: false, why: null, read: hoursAgo(2), latest: fields.read === undefined ? hoursAgo(2) : fields.read, ...fields });
export const part = (card: string, fields: Partial<ReaderPayload["parts"][number]> = {}): ReaderPayload["parts"][number] => ({ card, section: null, nth: null, alone: false, draft: "0123456789ab", basis: { text: "t", free: [], remind: [], explain: ["synchronisation"] }, taught: {}, ...fields });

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
    replaced: null,
    written: {},
    notes: [],
    ...fields,
  };
}

// The same report as another card's reader left it.
export const readAs = (card: string, fields: Partial<ReaderPayload> = {}): ReaderPayload =>
  reading({ parts: [part(card)], states: [state(card)], findings: FINDINGS.map((one) => ({ ...one, card })), ...fields });

export const LINE = { term: "event log", definition: "a record of each change, in order", unit: "ch-data", title: "Data", sentence: "An event log keeps each change." };

export const cardRow = (name: string, title: string, fields: Partial<CardRow> = {}): CardRow => ({ name, title, reader: "An engineer.", sample: false, hides_sample: false, problems: 0, ...fields });
export const CARD_ROWS = [cardRow("ece", "ECE", { sample: true }), cardRow("mine", "ECE + ME"), cardRow("broken", "Broken", { problems: 2 })];

export const CARD_TEXT = "# ECE + ME\n\n## Reader\nAn engineer.\n\n## Use freely\n- calculus\n\n## Explain at first use\n### software\n- synchronisation\n- broker\n### machines\n- bearing\n";
export const shownCard = (name: string, text: string, expect = "1") => ({ verb: "profile card show" as const, command: "c", version: "1", row: cardRow(name, "ECE + ME"), text, path: `/p/${name}.md`, expect: expect.repeat(64), notes: [] });
export const wrote = (verb: string, expect = "2") => ({ verb, command: "c", version: "1", name: "mine", path: "/p/mine.md", expect: expect.repeat(64), notes: [] });
