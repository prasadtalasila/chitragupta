import { vi } from "vitest";

import { saveDraftText } from "@/api/draftText";
import { getSections, placeFeedback } from "@/api/feedback";
import { getSources } from "@/api/sources";
import type { FeedbackEvent } from "@/api/generated/webapp/agent-event";
import { forgetAll } from "@/cards/feedback/held";
import { useAgentStore } from "@/stores/agent";

import { FACTORY, SYNC } from "./corpus-data";
import { settle } from "./landing-dom";
import { DRAFT, sources, spanOf, TEXT } from "./sources-data";
import { click, disk, setUp } from "./sources-dom";
import { GATE } from "./style-cards-data";

type Told = FeedbackEvent["comments"][number];

export const RUN = { id: "r0123456789ab", harness: "claude-code", session: "s1" };
export const STEP = `A twin keeps its state in step with the asset [@${SYNC}].`;
export const BETTER = `A twin lags the asset by seconds [@${SYNC}].`;
export const WRAPPED = `Factories schedule maintenance\nwith quantum annealers [@${FACTORY}].`;

export function comment(id: string, fields: Partial<Told> = {}): Told {
  const quote = fields.quote ?? STEP;
  const span = spanOf(quote);
  return { id, kind: "note", line: span.from_line, span, quote, text: "Say how.", warnings: [], ...fields };
}

export const REWRITE = comment("aaaa1111", { kind: "rewrite", text: BETTER, warnings: ["Adds the number 7"] });
export const QUESTION = comment("bbbb2222", { kind: "question", quote: WRAPPED, text: "Why quantum?" });
export const NOTE = comment("cccc3333", { quote: "Lines run three shifts" });

export function told(comments: Told[] = [REWRITE, QUESTION, NOTE], draft = DRAFT): FeedbackEvent {
  return { kind: "feedback", seq: 9, agent: null, draft, section: "Twins", comments, run: RUN };
}

export async function tell(event: FeedbackEvent = told()): Promise<void> {
  const agent = useAgentStore();
  agent.receive({ ...event, seq: agent.lastSeq + 1 });
  await settle();
}

// The core's own answer, over the text on disk.
export function placed(quotes: Record<string, string>) {
  const places = Object.entries(quotes)
    .filter(([, quote]) => disk.text.split(quote).length === 2)
    .map(([id, quote]) => ({ id, quote, line: spanOf(quote, disk.text).from_line, span: spanOf(quote, disk.text) }));
  return { fingerprint: disk.expect, places };
}

export function setUpFeedback(): void {
  setUp();
  forgetAll();
  disk.text = TEXT;
  vi.mocked(getSources).mockImplementation(async () => sources({ cards: [] }));
  vi.mocked(placeFeedback).mockImplementation(async (_draft, quotes) => placed(quotes));
  vi.mocked(saveDraftText).mockImplementation(async (draft, text) => {
    Object.assign(disk, { text, expect: "f".repeat(64) });
    return { draft, expect: disk.expect, snapshot: null, gate: GATE, agent_bound: false } as never;
  });
  vi.mocked(getSections).mockResolvedValue({ sections: [] } as never);
}

export const card = (id: string) => document.querySelector<HTMLElement>(`[data-feedback-card="${id}"]`);
export const ids = () => [...document.querySelectorAll<HTMLElement>("[data-feedback-card]")].map((found) => found.dataset.feedbackCard);
export const save = () => click(document.querySelector<HTMLElement>("[data-editor-save]")!);

export async function openCard(id: string): Promise<HTMLElement> {
  const toggle = card(id)!.querySelector<HTMLElement>("[data-row-toggle]")!;
  if (toggle.getAttribute("aria-expanded") !== "true") await click(toggle);
  return card(id)!;
}
