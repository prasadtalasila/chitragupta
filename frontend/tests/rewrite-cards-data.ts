import { vi } from "vitest";

import { placeFeedback } from "@/api/feedback";
import type { RewriteEvent } from "@/api/generated/webapp/agent-event";
import { forgetRewrites, refineRewrite, rewriteState } from "@/api/rewrite";
import { forgetAll } from "@/cards/rewrite/held";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";

import { SESSION } from "./agent-dom";
import { FACTORY, SYNC } from "./corpus-data";
import { placed, RUN, setUpFeedback, STEP } from "./feedback-data";
import { settle } from "./landing-dom";
import { DRAFT, spanOf } from "./sources-data";
import { button, click, opened, text } from "./sources-dom";

type Reply = NonNullable<RewriteEvent["reply"]>;

export const ID = "0123456789abcdef";
export const OTHER = "fedcba9876543210";
export const SELECTED = "keeps its state in step with the asset";
export const FIRST = "lags the asset by seconds";
export const SECOND = "follows the asset";
export const NONE = "No kept evidence supports this.";
export const GONE = "The webapp no longer holds that rewrite. Select the words again.";
export const LEAD = "A twin ";
export const TRAIL = ` [@${SYNC}].`;
export const whole = (words: string) => `${LEAD}${words}${TRAIL}`;
export const LINES = `Lines run three shifts`;

export function event(fields: Partial<RewriteEvent> = {}): RewriteEvent {
  const quote = fields.place?.quote ?? STEP;
  const span = spanOf(quote);
  return {
    kind: "rewrite",
    seq: 1,
    agent: null,
    id: ID,
    draft: DRAFT,
    action: "tighten",
    label: "Tighten",
    state: "writing",
    asked: "Tighten “keeps its state in step…”",
    selected: SELECTED,
    place: { id: fields.id ?? ID, line: span.from_line, span, quote },
    reply: null,
    kept: null,
    run: null,
    why: null,
    ...fields,
  };
}

export function reply(words: string, id = "aaaa1111", fields: Partial<Reply> = {}): Reply {
  const span = spanOf(STEP);
  return { comment: { id, kind: "rewrite", line: span.from_line, span, quote: STEP, text: whole(words), warnings: [] }, words, lead: LEAD, trail: TRAIL, counts: [8, 5], support: [], ...fields };
}

export const done = (words = FIRST, fields: Partial<RewriteEvent> = {}) => event({ state: "done", reply: reply(words, words === FIRST ? "aaaa1111" : "bbbb2222"), run: RUN, ...fields });
export const failed = (why: string, fields: Partial<RewriteEvent> = {}) => event({ state: "failed", why, ...fields });
export const elsewhere = (fields: Partial<RewriteEvent> = {}) => event({ id: OTHER, selected: LINES, place: { id: OTHER, line: 7, span: spanOf(LINES), quote: LINES }, ...fields });

export async function tell(...events: RewriteEvent[]): Promise<void> {
  const agent = useAgentStore();
  for (const each of events) {
    agent.receive({ ...each, seq: agent.lastSeq + 1 });
    await settle();
  }
}

export const answered = (words?: string) => tell(event(), done(words));

export function begins(turn = 1): void {
  const agent = useAgentStore();
  agent.receive({ kind: "prompt", seq: agent.lastSeq + 1, agent: null, text: "x", turn });
}

export async function ends(): Promise<void> {
  const agent = useAgentStore();
  agent.receive({ kind: "turn_end", seq: agent.lastSeq + 1, agent: null, stop: "done", session_id: null, resume: null });
  await settle();
}

export function setUpRewrites(): void {
  setUpFeedback();
  forgetAll();
  vi.mocked(placeFeedback).mockImplementation(async (_draft, quotes) => placed(quotes));
  vi.mocked(refineRewrite).mockResolvedValue({ id: ID });
  vi.mocked(rewriteState).mockResolvedValue([]);
  vi.mocked(forgetRewrites).mockResolvedValue();
}

export async function ready(props?: Record<string, unknown>) {
  const mounted = await opened(props);
  useAgentStore().$patch({ session: { ...SESSION } });
  useConnectionStore().link = "connected";
  await settle();
  return mounted;
}

export const card = (id = ID) => document.querySelector<HTMLElement>(`[data-rewrite-card="${id}"]`);
export const ids = () => [...document.querySelectorAll<HTMLElement>("[data-rewrite-card]")].map((found) => found.dataset.rewriteCard);
export async function unfold(id = ID): Promise<HTMLElement> {
  const toggle = card(id)!.querySelector<HTMLElement>("[data-row-toggle]")!;
  if (toggle.getAttribute("aria-expanded") !== "true") await click(toggle);
  return card(id)!;
}
export const press = (name: string, id = ID) => click(button(card(id)!, name));
export const names = (id = ID) => [...card(id)!.querySelectorAll("button")].slice(1).map((found) => text(found));
export const box = (id = ID) => card(id)!.querySelector<HTMLInputElement>("[data-refine]")!;
export const quotes = (id = ID) => [...card(id)!.querySelectorAll("[data-words]")].map(text);
export const sentences = (id = ID) => [...card(id)!.querySelectorAll("blockquote")].map((found) => found.textContent);

export async function refine(words: string): Promise<void> {
  box().value = words;
  box().dispatchEvent(new Event("input"));
  await settle();
  box().focus();
  box().form!.requestSubmit();
  await settle();
}

export const SUPPORT = [
  { citekey: SYNC, kind: "quote" as const, text: "a stale twin must say so" },
  { citekey: FACTORY, kind: "claim" as const, text: "It scheduled two shifts." },
];
