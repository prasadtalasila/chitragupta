import type { DossierStylePayload } from "@/api/generated/draft/dossier/style";

import { FACTORY, OVERVIEW, SYNC } from "./corpus-data";

export const LEARNT_PATH = "/api/draft/dossier/style?";
export const FROM = "/api/draft/dossier/style/from";
export const NOTE = "/api/draft/style-notes/show?";

const ENVELOPE = { verb: "draft dossier style" as const, command: "c", version: "1", notes: [] };
const row = (feature: string, low: string, high: string, papers = 3, values = "") => ({ feature, low, high, papers, values, repair: "guidance" });

export function learnt(fields: Partial<DossierStylePayload> = {}): DossierStylePayload {
  return {
    ...ENVELOPE,
    path: "/p/content/dossiers/dt-overview/survey/style.md",
    source: 'collection "Digital Twins" (3 papers)',
    papers: [FACTORY, OVERVIEW, SYNC],
    chosen: { collections: [{ name: "Digital Twins", slug: "twins" }], papers: [] },
    rows: [row("avg-sentence-words", "18.2", "24.6"), row("passive-share", "-", "-", 2), row("longest-sentence-words", "41", "63"), row("we-per-paragraph-max", "2", "2"), row("heading-case", "-", "-", 3, "sentence x2, title x1")],
    observed: [
      { pattern: "Opens each section with the problem, then the approach", seen_in: [OVERVIEW, FACTORY] },
      { pattern: "Ends on cost.", seen_in: [] },
    ],
    conflicts: [
      { what: "longest-sentence-words", standard: "§9, sentence length is not checked mechanically", found_by: "table" },
      { what: "Related work in date order", standard: "§11, by theme", found_by: "skill" },
    ],
    edited: [],
    check: true,
    copied: {},
    note_states: { [OVERVIEW]: "fresh", [SYNC]: "stale", [FACTORY]: "missing" },
    unreadable: [],
    ...fields,
  };
}

export const EMPTY = { papers: [], chosen: { collections: [], papers: [] } };
export const ABSENT = { status: 404, reason: "not_found", message: "style.md does not exist -- run `dossier style --from` first." };
export const DAMAGED = { status: 422, reason: "refused", message: "style.md cannot be read: style.md line 12: not a Measured table row. Fix the line it names, or delete style.md and re-run `dossier style --from`." };
export const noteOf = (citekey: string) => ({ verb: "draft style-notes show", command: "c", version: "1", notes: [], citekey, state: "fresh", note: `What ${citekey} does.\n\nIt opens on the problem.`, fingerprint: "f" });
