import { vi } from "vitest";

import { answer } from "./corpus-data";
import { CONFIRMED, DRAFT, ENVELOPE, GATE, ROW, style, TEXT } from "./style-cards-data";

const SURVEY = "dt-overview/survey";
const place = (sentence: string, reason: string | null = null) => ({ draft: SURVEY, date: "2026-12-22", sentence, reason });

export const UTILIZE = {
  id: "p0000001", kind: "silence", rule: "Microsoft.Wordiness", match: "utilize", replacement: null, count: 5, drafts: 2,
  says: "You dismissed “utilize” 5 times in 2 drafts.", asks: "Stop reporting “utilize”?", done: "“utilize” is no longer reported.",
  places: [place("we utilize it", "house usage"), place("they utilize it."), place("a"), place("b"), place("c")],
};
export const COMPRISES = {
  id: "p0000002", kind: "write", rule: "chitragupta.ComprisedOf", match: "is comprised of", replacement: "comprises", count: 6, drafts: 2,
  says: "You fixed “is comprised of” → “comprises” 6 times in 2 drafts.", asks: "Tell the skills to write “comprises”?", done: "The skills will write “comprises”.",
  places: [place("a"), place("b"), place("c"), place("d"), place("e"), place("f")],
};

export type Proposal = typeof UTILIZE | typeof COMPRISES;

export function inForce(one: Omit<Proposal, "asks" | "done" | "places">, says = `Not reported: “${one.match}”`) {
  const { id, kind, rule, match, replacement, count, drafts } = one;
  return { id, kind, rule, match, replacement, count, drafts, date: "2026-12-24", says, applies: true };
}

export const WORDS = inForce(UTILIZE);
export const WRITE = inForce(COMPRISES, "Write “comprises”, not “is comprised of”");
export const RULE = { ...WORDS, id: "p0000003", match: null, says: "Not reported: wordy phrases" } as unknown as typeof WORDS;

export const PROTECTED = { ...WORDS, id: "p0000005", rule: "Vale.Spelling", match: "twin", says: "No effect: Vale.Spelling is always reported", applies: false };

type Answers = Record<string, () => Promise<unknown>>;

export function preferencesServer({ proposals = [UTILIZE] as Proposal[], preferences = [] as ReturnType<typeof inForce>[], plans = {} as Answers } = {}) {
  const state = { proposals, preferences, plans, silenced: 0, findings: style().drafts[0]!.findings as { rule: string }[] };
  const listed = (verb: string) => answer({ ...ENVELOPE, verb: `draft preferences ${verb}`, proposals: state.proposals, preferences: state.preferences });
  const writes: Record<string, (id: string) => void> = {
    accept(id) {
      const taken = state.proposals.find((one) => one.id === id)!;
      state.preferences = [...state.preferences, inForce(taken, taken.kind === "write" ? WRITE.says : WORDS.says)];
    },
    decline: () => undefined,
    remove: (id) => void (state.preferences = state.preferences.filter((one) => one.id !== id)),
  };
  const fetcher = vi.fn((path: string, init?: RequestInit) => {
    const bare = path.split("?")[0]!;
    if (state.plans[bare] && (bare !== "/api/draft/text" || init?.method === "POST")) return state.plans[bare]();
    const verb = bare.split("/api/draft/preferences/")[1];
    if (verb) {
      const id = init?.body ? (JSON.parse(String(init.body)) as { id: string }).id : "";
      writes[verb]?.(id);
      if (id) state.proposals = state.proposals.filter((one) => one.id !== id);
      return listed(verb);
    }
    if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: TEXT, expect: "e".repeat(64) });
    if (path === "/api/draft/text") return answer({ draft: DRAFT, expect: "f".repeat(64), snapshot: null, gate: GATE, agent_bound: false });
    if (bare === "/api/draft/style") {
      const payload = style(state.findings);
      return answer({ ...payload, drafts: [{ ...payload.drafts[0], silenced: state.silenced }] });
    }
    if (path === "/api/confirm") return answer(CONFIRMED);
    if (path === "/api/draft/style/dismiss") return answer({ payload: { ...ENVELOPE, verb: "draft style dismiss", draft: DRAFT, dismissed: { id: "w.0001", ...ROW } }, snapshot: null, gate: null });
    if (path === "/api/draft/style/restore") return answer({ payload: { ...ENVELOPE, verb: "draft style restore", draft: DRAFT, restored: { id: "w.0001", ...ROW } }, snapshot: null, gate: null });
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  const calls = (path: string) => fetcher.mock.calls.filter(([found]) => found.split("?")[0] === path);
  return {
    state,
    answersAfter(path: string, until: Promise<unknown>, id = "") {
      state.plans[path] = async () => {
        await until;
        delete state.plans[path];
        return fetcher(path, { method: "POST", body: JSON.stringify({ id }) });
      };
    },
    asked: (path: string) => calls(path).length,
    sent: (path: string) => calls(path).filter(([, init]) => init?.body).map(([, init]) => JSON.parse(String(init!.body)) as Record<string, unknown>),
  };
}
