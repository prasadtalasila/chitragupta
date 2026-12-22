import { vi } from "vitest";

import * as client from "@/api/client";
import { getSources } from "@/api/sources";
import { getVerbatimCards, refileVerbatim, runVerbatim } from "@/api/verbatim";

import { sources } from "./sources-data";
import { click, disk, section, setUp, text } from "./sources-dom";
import { TEXT, verbatim } from "./verbatim-data";

export function setUpVerbatim(): void {
  setUp();
  disk.text = TEXT;
  vi.mocked(getSources).mockImplementation(async () => sources({ cards: [] }));
  vi.mocked(getVerbatimCards).mockImplementation(async () => verbatim());
  vi.mocked(refileVerbatim).mockResolvedValue();
  vi.mocked(runVerbatim).mockResolvedValue();
}

export const BUSY = new client.Refusal("conflict", "", { reason: "conflict", message: "The same command, with the same arguments, is already running or waiting, so this one was dropped.", exit_code: 1 });
export const GONE = new client.Refusal("no answer");
export const OFFLINE = "The server is not answering.";
export const card = (id: string) => document.querySelector<HTMLElement>(`[data-verbatim-card^="${id}:"]`)!;
export const shownIds = () => [...document.querySelectorAll<HTMLElement>("[data-verbatim-card]")].map((found) => found.dataset.verbatimCard!.split(":")[0]);
export const status = () => text(document.querySelector('[data-status-dot="Verbatim"]'));
export const dot = () => document.querySelector('[data-status-dot="Verbatim"]')?.getAttribute("data-state");
export const alert = () => document.querySelector("[data-verbatim-messages] [role=alert]");
export const toast = () => document.querySelector("[data-verbatim-toast]");
export const chips = () => [...document.querySelectorAll('[aria-label="Verbatim"] [data-chip]')].map((found) => text(found));
export const report = () => section("Verbatim");
export const save = () => click(document.querySelector<HTMLElement>("[data-editor-save]")!);

export async function openCard(id: string): Promise<HTMLElement> {
  const toggle = card(id).querySelector<HTMLElement>("[data-row-toggle]")!;
  if (toggle.getAttribute("aria-expanded") !== "true") await click(toggle);
  return card(id);
}

export async function fold(id: string): Promise<HTMLElement> {
  const toggle = card(id).querySelector<HTMLElement>("[data-row-toggle]")!;
  if (toggle.getAttribute("aria-expanded") === "true") await click(toggle);
  return card(id);
}
