import type { AgendaEntry, AgendaItemEntry } from "@/api/generated/draft/dossier/status";

export const item = (id: string, kind: string, summary: string, fields: Partial<AgendaItemEntry> = {}): AgendaItemEntry => ({ id, class: kind, summary, section: null, citekey: null, unattended: false, reading: null, ...fields });
export const WRONG = item("cccc", "reader-correction", "twenty-eight systems: 28 of 43", { section: "2. Trust", reading: { cards: ["mine", "ece"], term: null, sense: null, quote: "twenty-eight systems described as twins", why: "Twenty-eight of forty is 70 %, and the text says most.", fix: "twenty-eight of the forty" } });
export const TERM = item("aaaa", "reader-wording", "synchronisation: New", { reading: { cards: ["mine"], term: "synchronisation", sense: null, quote: "its last synchronisation", why: "New to this reader.", fix: "its last update" } });
export const PROSE = item("p", "prose", "A prose finding");
export const agendaOf = (items: AgendaItemEntry[]): AgendaEntry => ({ path: "content/review/a.agenda.json", filed_at: "t", older_than_draft: false, items });
