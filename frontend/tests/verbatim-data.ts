import type { VerbatimCard, VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";

import { FACTORY, INTEROP, OVERVIEW, SYNC } from "./corpus-data";
import { DRAFT, OPENED, spanOf } from "./sources-data";
import { TEXT } from "./uncited-data";

export { TEXT };
export const COPIED = "A digital model exchanges data with its physical\ncounterpart only through manual steps";
const THEMES = "the sample corpus into three themes";
const SURVEYED = "synthetic survey\nof forty deployments, twenty-eight systems described as twins were, by";
const TRUSTED = "A twin is only as trustworthy as its last synchronisation";
const MARKED = "Marking staleness explicitly";
const DRIFT = "both during slow thermal drift that never crossed";

const plain = (text: string) => [{ text, mark: "none" as const }];
const passage = (page: number, index: number) => ({ page, text: "words", digest: `d${index}`, index, count: 9 });

function card(id: string, passed: string, fields: Partial<VerbatimCard>): VerbatimCard {
  const span = spanOf(passed, TEXT);
  return {
    id,
    line: span.from_line,
    span,
    kind: "copied",
    state: "open",
    cites_source: true,
    cites_shown: true,
    quoted: false,
    citekey: OVERVIEW,
    page: 5,
    end_page: 5,
    score: null,
    matched_words: 13,
    draft: plain(passed),
    source: null,
    passage: passage(5, 2),
    also: [],
    quote: null,
    agenda_ids: [`a-${id}`],
    accepted_ids: [],
    needs_refile: false,
    ...fields,
  };
}

export const CARDS: VerbatimCard[] = [
  card("copied", COPIED, { quote: { match: COPIED, text: `"${COPIED}"` } }),
  card("bare", THEMES, { citekey: INTEROP, cites_source: false, cites_shown: false, matched_words: 6, page: 5, end_page: 6, also: [{ citekey: FACTORY, page: 10, end_page: 10 }, { citekey: SYNC, page: 2, end_page: 3 }] }),
  card("gapped", SURVEYED, { kind: "near copy", matched_words: 12 }),
  card("near", TRUSTED, { kind: "near copy", citekey: SYNC, draft: plain(TRUSTED), source: plain(`${TRUSTED}.`) }),
  card("cited", DRIFT, {
    kind: "restated",
    state: "cited",
    citekey: SYNC,
    draft: [{ text: "both during ", mark: "none" }, { text: "slow thermal", mark: "changed" }, { text: " drift that never crossed", mark: "none" }],
    source: [{ text: "<b>Always</b>", mark: "dropped" }, { text: " during ", mark: "none" }, { text: "gradual", mark: "changed" }, { text: " drift", mark: "none" }],
    passage: null,
  }),
  card("restated", MARKED, { kind: "restated", citekey: FACTORY, cites_source: false, cites_shown: false, source: plain("Marks show staleness") }),
];

export function verbatim(fields: Partial<VerbatimCardsPayload> = {}): VerbatimCardsPayload {
  return {
    notice: "n",
    aid: "verbatim",
    verb: "review verbatim-cards",
    draft: DRAFT,
    command: "c",
    version: "1",
    note: null,
    fingerprint: OPENED,
    latex: false,
    formats: ["md", "tex"],
    restatements: { run_at: new Date(Date.now() - 2 * 86_400_000).toISOString(), seconds: 101, changed: 0, not_run: [] },
    scan_running: false,
    cards: CARDS,
    notes: [],
    ...fields,
  };
}

export const by = (id: string, fields: Partial<VerbatimCard>): VerbatimCard[] => CARDS.map((one) => (one.id === id ? { ...one, ...fields } : one));
export const keyFor = (one: VerbatimCard) => `${one.id}:${one.line}:${one.span.from_col}`;
export const accepted = (id: string) => by(id, { state: "accepted", accepted_ids: [`a-${id}`] });
export const restatements = (fields: Partial<VerbatimCardsPayload["restatements"]>) => ({ ...verbatim().restatements, ...fields });
export const EMBED = { tier: "embedding" as const, reason: "the restatement tier has not been run for this draft -- run `review verbatim scan <draft> --write`", partial: false };
