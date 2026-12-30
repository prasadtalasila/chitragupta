import { vi } from "vitest";

import * as client from "@/api/client";
import { getSections } from "@/api/feedback";
import { listCards } from "@/api/profile";
import { fileAgenda, forgetKnown, getReading, getTaught, markKnown } from "@/api/reader";
import { getSources } from "@/api/sources";
import { useAgentStore } from "@/stores/agent";

import { settle } from "./landing-dom";
import { CARD_ROWS, marked, reading } from "./reader-data";
import { sources } from "./sources-data";
import { click, disk, section, setUp, text } from "./sources-dom";
import { TEXT } from "./uncited-data";

export const refused = (message: string, reason = "conflict") => new client.Refusal(reason, "", { reason: reason as never, message, exit_code: 1 });
export const NONE_YET = refused("No reader has read this draft yet.", "not_found");
export const TAUGHT = { terms: [], no_glossary: [], drafts: [], book: null as string | null, notes: [] };

export function setUpReader(): void {
  setUp();
  disk.text = TEXT;
  vi.mocked(getSources).mockImplementation(async () => sources({ cards: [] }));
  vi.mocked(getReading).mockReset().mockImplementation(async () => reading());
  vi.mocked(getTaught).mockReset().mockResolvedValue(TAUGHT);
  vi.mocked(markKnown).mockReset().mockResolvedValue(marked());
  vi.mocked(forgetKnown).mockReset().mockResolvedValue({ verb: "review reader" });
  vi.mocked(fileAgenda).mockReset().mockResolvedValue();
  vi.mocked(listCards).mockReset().mockResolvedValue({ verb: "profile card list", command: "c", version: "1", cards: CARD_ROWS, notes: [] });
  vi.mocked(getSections).mockReset().mockResolvedValue({ sections: [] } as never);
}

export const card = (id: string) => document.querySelector<HTMLElement>(`[data-reader-card$=":${id}"]`)!;
export const shownIds = () => [...document.querySelectorAll<HTMLElement>("[data-reader-card]")].map((found) => found.dataset.readerCard);
export const dot = () => document.querySelector<HTMLElement>('[data-status-dot="Reader"]');
export const alert = () => document.querySelector("[data-reader-messages] [role=alert]");
export const toast = () => document.querySelector<HTMLElement>("[data-reader-toast]");
export const report = () => section("Reader");
export const chips = () => [...document.querySelectorAll('[aria-label="Reader"] [data-chip]')].map((found) => text(found));
export const prompt = () => useAgentStore().draftText;

export async function openCard(id: string): Promise<HTMLElement> {
  const toggle = card(id).querySelector<HTMLElement>("[data-row-toggle]")!;
  if (toggle.getAttribute("aria-expanded") !== "true") await click(toggle);
  return card(id);
}

export async function change(select: HTMLSelectElement, value: string): Promise<void> {
  select.value = value;
  select.dispatchEvent(new Event("change", { bubbles: true }));
  await settle();
}

let calls = 0;
// A command of the agent's or, with `agent`, of a subagent's, and how it ended.
export async function runs(subject: string, ok = true, agent: string | null = null): Promise<void> {
  const store = useAgentStore();
  const call = `c${calls++}`;
  store.receive({ kind: "command", seq: store.lastSeq + 1, agent, call, tool: "Bash", subject });
  store.receive({ kind: "result", seq: store.lastSeq + 1, agent, call, ok, output: "", truncated: false });
  await settle();
}
