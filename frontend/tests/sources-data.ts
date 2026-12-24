import type { SourceCard, SourcesPayload } from "@/api/generated/review/sources";

import { ANOMALY, FACTORY, INTEROP, OVERVIEW, SYNC } from "./corpus-data";

export const DRAFT = "content/drafts/dt-overview/survey.md";
// The draft text's fingerprint as the editor opened it, and as a save leaves it.
export const OPENED = "e".repeat(64);
export const SAVED = "f".repeat(64);
export const TEXT = [
  "# Twins",
  "",
  `Digital twins mirror a physical asset [@${OVERVIEW}].`,
  `A twin keeps its state in step with the asset [@${SYNC}].`,
  "",
  "Factories schedule maintenance",
  `with quantum annealers [@${FACTORY}]. Lines run three shifts [@${INTEROP}].`,
  "",
  `Anomalies are rare [@${ANOMALY}].`,
  "",
].join("\n");

const SENTENCES: Record<string, string> = {
  [OVERVIEW]: `Digital twins mirror a physical asset [@${OVERVIEW}].`,
  [SYNC]: `A twin keeps its state in step with the asset [@${SYNC}].`,
  [FACTORY]: `Factories schedule maintenance\nwith quantum annealers [@${FACTORY}].`,
  [INTEROP]: `Lines run three shifts [@${INTEROP}].`,
  [ANOMALY]: `Anomalies are rare [@${ANOMALY}].`,
};

// The citing sentence's span in TEXT, as the core sends it: lines from 1, columns from 0.
export function spanOf(sentence: string, text = TEXT) {
  const at = (offset: number) => {
    const before = text.slice(0, offset).split("\n");
    return [before.length, before.at(-1)!.length] as const;
  };
  const start = text.indexOf(sentence);
  const [from_line, from_col] = at(start);
  const [to_line, to_col] = at(start + sentence.length);
  return { from_line, from_col, to_line, to_col };
}

const passage = (page: number, text: string, index: number) => ({ page, text, digest: `d${index}`, index, count: 9 });
const same = (score: number) => ({ score, same_passage: true, passage: null, passage_known: true, stale: false });

function card(citekey: string, line: number, claim: string, fields: Partial<SourceCard>): SourceCard {
  const sentence = SENTENCES[citekey]!;
  const span = spanOf(sentence);
  const id = `id-${citekey}`;
  return { id, key: `${id}:${span.from_line}:${span.from_col}`, line, citekey, claim, band: "supported", state: "supported", passage: null, support: null, note: null, span, agenda_ids: [], accepted_ids: [], ...fields };
}

export const CARDS: SourceCard[] = [
  card(OVERVIEW, 3, "Digital twins mirror a physical asset.", { passage: passage(2, "Digital twins mirror a physical asset in real time.", 1), support: same(0.91) }),
  card(SYNC, 4, "A twin keeps its state in step with the asset.", {
    band: "weak",
    state: "weak",
    passage: passage(2, "the virtual entity can only observe the physical entity", 3),
    support: { score: 0.88, same_passage: false, passage: { page: 6, text: null, digest: "d4", index: 4, count: 9 }, passage_known: true, stale: false },
    agenda_ids: ["u-sync", "s-sync"],
  }),
  card(FACTORY, 7, "Factories schedule maintenance with quantum annealers.", { band: "no support found", state: "no support", support: same(0.12), agenda_ids: ["u-fac"] }),
  card(INTEROP, 7, "Lines run three shifts.", { state: "check", passage: passage(4, "Of the 43 deployments reviewed, 28 met only the criteria of a digital shadow", 5), support: same(0.08), agenda_ids: ["s-int"] }),
  card(ANOMALY, 9, "Anomalies are rare.", { band: "weak", state: "accepted", passage: passage(1, "Anomalies are rare in practice.", 0), agenda_ids: ["u-ano"], accepted_ids: ["u-ano"] }),
];

export function sources(fields: Partial<SourcesPayload> = {}): SourcesPayload {
  return {
    notice: "n",
    aid: "provenance",
    verb: "review sources",
    draft: DRAFT,
    command: "c",
    version: "1",
    provenance_report: "current",
    support_report: "stale",
    changed_since_support: 3,
    support_modified: "2026-12-14T00:00:00Z",
    support_seconds: 460,
    support_formats: ["md", "tex"],
    fingerprint: OPENED,
    citations: 5,
    recheck_running: false,
    support_running: false,
    cards: CARDS,
    sentences: [],
    notes: [],
    ...fields,
  };
}

export const by = (citekey: string, fields: Partial<SourceCard>): SourceCard[] => CARDS.map((one) => (one.citekey === citekey ? { ...one, ...fields } : one));
