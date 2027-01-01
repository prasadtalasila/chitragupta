import { afterEach, beforeEach, expect, vi } from "vitest";

import * as client from "@/api/client";
import { buffers } from "@/editor/buffers";
import DraftEditor from "@/editor/DraftEditor.vue";
import { SPELLING } from "@/editor/findings";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { view } from "./style-dom";
import { CONFIRMED, DRAFT, ENVELOPE, GATE, style } from "./style-cards-data";

export const TEXT = "# T\nWe recieve teh data.\nIt is very large.\n";
export const HEX = "e".repeat(64);

export const occurrence = (id: string, line: number, column: number, end_column: number, extra: object = {}) => ({ id, line, column, end_column, sentence: { from_line: line, from_col: 0, to_line: line, to_col: 20 }, ...extra });
export const group = (rule: string, match: string, occurrences: object[]) => ({ rule, match, line: 1, message: `${match} says.`, severity: "warning", count: 1, dismissed: 0, id: match, occurrences });
export const WORDY = group("Microsoft.Wordiness", "very", [occurrence("w.1", 3, 7, 10)]);
export const SAVED = [
  group(SPELLING, "recieve", [occurrence("r.1", 2, 4, 10)]),
  group(SPELLING, "teh", [occurrence("t.1", 2, 12, 14, { dismissed: { reason: null, date: "2026-12-01" } })]),
  WORDY,
];

export const live = (id: string, match: string, line: number, column: number) => ({ id, check: "spelling", rule: SPELLING, severity: "warning", message: `'${match}' may be misspelt.`, match, line, column, end_line: line, end_column: column + match.length - 1 });
export const LIVE = { draft: DRAFT, findings: [live("r.1", "recieve", 2, 4)], warnings: [] as string[] };

export interface Plan {
  text?: string;
  styled?: () => Promise<unknown>;
  live?: (text: string) => Promise<unknown>;
  suggest?: () => Promise<unknown>;
  add?: () => Promise<unknown>;
}

export function server(plan: Plan = {}) {
  const fetcher = vi.fn((path: string, init?: RequestInit) => {
    const body = init?.body ? JSON.parse(String(init.body)) : {};
    if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: plan.text ?? TEXT, expect: HEX });
    if (path.startsWith("/api/draft/style/suggest?")) return plan.suggest ? plan.suggest() : answer({ ...ENVELOPE, verb: "draft style suggest", word: "recieve", suggestions: ["receive", "relieve"] });
    if (path === "/api/draft/style/live") return plan.live ? plan.live(body.text) : answer(LIVE);
    if (path.startsWith("/api/draft/style?")) return plan.styled ? plan.styled() : answer(style(SAVED));
    if (path === "/api/confirm") return answer(CONFIRMED);
    if (path === "/api/draft/style/add-word") return plan.add ? plan.add() : answer({ payload: { ...ENVELOPE, verb: "draft style add-word", word: "recieve", path: "content/style/spelling.txt", added: true }, snapshot: null, gate: null });
    if (path === "/api/draft/text") return answer({ draft: DRAFT, expect: HEX, snapshot: null, gate: GATE, agent_bound: false });
    return new Promise(() => undefined);
  });
  vi.stubGlobal("fetch", fetcher);
  const calls = () => fetcher.mock.calls.filter(([path]) => path === "/api/draft/style/live");
  return { fetcher, calls };
}

export async function opened(props: Record<string, unknown> = {}) {
  const mounted = await mountWithApp(DraftEditor, { draft: DRAFT, ...props });
  await vi.waitFor(() => expect(document.querySelector(".cm-content")).not.toBeNull());
  await settle();
  return mounted;
}

export const content = () => document.querySelector(".cm-content") as HTMLElement;
export const underlined = () => [...document.querySelectorAll(".cm-style-warning")].map((found) => found.textContent);
export const card = (id: string) => document.querySelector(`[data-style-card="${id}"]`) as HTMLElement;
export const idle = async (ms = 1000) => {
  await vi.advanceTimersByTimeAsync(ms);
  await settle();
};
export const type = async (insert: string, from = 0) => {
  view().dispatch({ changes: { from, insert } });
  await settle();
};
export async function open(id: string): Promise<void> {
  (card(id).querySelector("[data-row-toggle]") as HTMLButtonElement).click();
  await settle();
}

export function typing(): void {
  beforeEach(() => {
    sessionStorage.setItem("chitragupta.token", "t");
    client.adoptToken(window);
    vi.stubGlobal("innerWidth", 1440);
    vi.useFakeTimers({ shouldAdvanceTime: true });
  });

  afterEach(() => {
    unmountAll();
    buffers.clear();
    localStorage.clear();
    vi.useRealTimers();
  });
}
