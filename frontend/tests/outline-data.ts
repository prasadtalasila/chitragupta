import { vi } from "vitest";

import { dossierList } from "./runs-data";
import { answer, hitOf, INTEROP, ledgerAnswer, OVERVIEW, ROWS, searchAnswer, SYNC } from "./corpus-data";
import { FACTORY, paperRead, served } from "./paper-dom";

export const SURVEY = "content/drafts/survey.md";
export const NOTES = "content/drafts/notes.md";
export const FIRST = "1. Introduction";
export const SECOND = "2. Keeping the twin true";
const ENVELOPE = { command: "python -m chitragupta.draft dossier outline content/drafts/survey.md --json", version: "1", notes: [] };

export function outlinePayload(fields: Record<string, unknown> = {}) {
  return {
    ...ENVELOPE,
    verb: "draft dossier outline",
    outline: "content/dossiers/survey/outline.md",
    check: false,
    sections: [
      { heading: FIRST, brief: "What a twin is.", claims: ["A twin mirrors an asset."], queries: ["digital twin definition", "twin taxonomy"], picks: [{ citekey: OVERVIEW, page: 1, span: "A digital twin mirrors a physical asset.", digest: "0123456789ab" }] },
      { heading: SECOND, brief: "", claims: [], queries: [], picks: [{ citekey: INTEROP, page: null, span: "Standards name the asset.", digest: "ba9876543210" }] },
    ],
    problems: [{ heading: SECOND, problem: "no queries" }, { heading: "", problem: "a stray line" }],
    ...fields,
  };
}

export function picked(fields: Record<string, unknown> = {}) {
  return { draft: SURVEY, outline: "content/dossiers/survey/outline.md", heading: SECOND, section: 2, added: true, skeleton: false, entry: "- x", command: "python -m chitragupta.draft dossier pick content/drafts/survey.md --json", notes: [], expect: "f".repeat(64), ...fields };
}

export const HIT_ROWS = [
  { ...hitOf(SYNC, "Second best."), score: 1.5, page: 2, passage_index: 0 },
  { ...hitOf(OVERVIEW, "A digital twin mirrors a physical asset."), score: 3, page: 1, passage_index: 1 },
  { ...hitOf(FACTORY, "A whole page."), score: 0.5 },
];

export function targetsOf(draft: string, exists: boolean | null) {
  const targets = exists === null ? null : { draft, dossier: true, outline: "content/dossiers/survey/outline.md", outline_exists: exists, draft_exists: true, sections: [] };
  return { targets, expect: "e".repeat(64), undossiered: [] };
}

export interface OutlinePlan {
  exists?: boolean | null;
  outline?: () => Promise<unknown>;
  pick?: () => Promise<unknown>;
  list?: () => Promise<unknown>;
  search?: () => Promise<unknown>;
  evidence?: () => Promise<unknown>;
  ledger?: () => Promise<unknown>;
  file?: () => Promise<unknown>;
  save?: () => Promise<unknown>;
  send?: () => Promise<unknown>;
  logged?: Record<string, unknown>;
}

function loggedPayload(path: string, { query, citekey }: Record<string, string>, fields: Record<string, unknown> = {}) {
  const written = { logged: "content/dossiers/survey/retrieval.md", log_error: null, ...fields };
  if (path.includes("/search/")) return { ...searchAnswer(query!, [HIT_ROWS[1]!]), unit: "passage", ...written };
  return { verb: "draft retrieve evidence", command: "c", version: "1", query, citekey, passages: ["Logged window."], passage_figures: [], chars: 14, notes: [], ...written };
}

export function outlineServer(plan: OutlinePlan = {}) {
  const fetcher = vi.fn((path: string, init?: RequestInit) => {
    const query = new URL(path, "http://x").searchParams;
    if (path.startsWith("/api/corpus/ledger") && query.get("find")) return plan.ledger ? plan.ledger() : answer(ledgerAnswer(path));
    if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path, { rows: ROWS.filter((found) => found.citekey !== INTEROP) }));
    if (paperRead(path)) return served(path);
    if (path.startsWith("/api/draft/dossier/outline")) return plan.outline ? plan.outline() : answer(outlinePayload());
    if (path.startsWith("/api/draft/dossier/pick-targets")) return answer(targetsOf(query.get("draft")!, plan.exists === undefined ? true : plan.exists));
    if (path === "/api/draft/dossier/pick") {
      const { draft, heading } = JSON.parse(String(init?.body)) as Record<string, string>;
      return plan.pick ? plan.pick() : answer(picked({ draft, heading }));
    }
    if (path === "/api/draft/dossier/list") return plan.list ? plan.list() : answer(dossierList(["survey", "notes"]));
    if (path === "/api/confirm") return answer({ title: "Log this retrieval?", text: "This runs the retrieval.", details: [], choices: null, expect: "c".repeat(64), snapshot: false, action: null, blocked: false });
    if (path.endsWith("/log")) return answer({ payload: loggedPayload(path, JSON.parse(String(init?.body)) as Record<string, string>, plan.logged), snapshot: null, gate: null });
    if (path.startsWith("/api/draft/retrieve/search")) return plan.search ? plan.search() : answer({ ...searchAnswer(query.get("q")!, HIT_ROWS), unit: query.get("unit") });
    if (path.startsWith("/api/draft/retrieve/evidence")) {
      return plan.evidence ? plan.evidence() : answer({ verb: "draft retrieve evidence", command: "python -m chitragupta.draft retrieve evidence --json", version: "1", query: query.get("query"), citekey: query.get("citekey"), passages: ["One window.", "Two windows."], passage_figures: [{ status: "not_indexed", cites: [], unresolved: [] }, { status: "not_indexed", cites: [], unresolved: [] }], chars: 20, logged: null, log_error: null, notes: [] });
    }
    if (path.startsWith("/api/draft/dossier/file?")) return plan.file ? plan.file() : answer({ draft: SURVEY, name: "outline.md", text: `# Survey\n\n## ${FIRST}\n`, expect: "e".repeat(64), editable: true });
    if (path === "/api/draft/dossier/file") return plan.save ? plan.save() : answer({ draft: SURVEY, name: "outline.md", expect: "f".repeat(64), snapshot: null, agent_bound: false });
    if (path === "/api/draft/query/send") {
      const { draft, heading, query: added } = JSON.parse(String(init?.body)) as Record<string, string>;
      return plan.send ? plan.send() : answer({ draft, outline: "content/dossiers/survey/outline.md", heading, queries: [`- ${added}`], picks: [], skeleton: false, applied: true, expect: "f".repeat(64) });
    }
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

export function sent(fetcher: ReturnType<typeof outlineServer>, path: string): Record<string, unknown>[] {
  return fetcher.mock.calls.filter(([found]) => found === path).map(([, init]) => JSON.parse(String((init as RequestInit).body)));
}

export function asked(fetcher: ReturnType<typeof outlineServer>, part: string): string[] {
  return fetcher.mock.calls.map(([found]) => String(found)).filter((found) => found.includes(part));
}
