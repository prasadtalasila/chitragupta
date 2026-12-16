import { vi } from "vitest";

import { getSources } from "@/api/sources";
import { getUncitedCards, refileUncited, searchPassages } from "@/api/uncited";

import { searchAnswer } from "./corpus-data";
import { sources } from "./sources-data";
import { click, disk, setUp, text } from "./sources-dom";
import { TEXT, uncited } from "./uncited-data";

export const writeText = vi.fn(async () => undefined);

export function setUpUncited(): void {
  setUp();
  disk.text = TEXT;
  Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
  vi.mocked(getSources).mockImplementation(async () => sources({ cards: [] }));
  vi.mocked(getUncitedCards).mockImplementation(async () => uncited());
  vi.mocked(refileUncited).mockResolvedValue();
  vi.mocked(searchPassages).mockImplementation(async (q) => searchAnswer(q));
}

export const card = (id: string) => document.querySelector<HTMLElement>(`[data-uncited-card^="${id}:"]`)!;
export const shownIds = () => [...document.querySelectorAll<HTMLElement>("[data-uncited-card]")].map((found) => found.dataset.uncitedCard!.split(":")[0]);
export const status = () => text(document.querySelector('[data-status-dot="Uncited"]'));
export const alert = () => document.querySelector("[data-uncited-messages] [role=alert]");
export const uncitedChips = () => [...document.querySelectorAll(`[aria-label="Uncited"] [data-chip]`)].map((found) => text(found));

export async function openCard(id: string): Promise<HTMLElement> {
  const toggle = card(id).querySelector<HTMLElement>("[data-row-toggle]")!;
  if (toggle.getAttribute("aria-expanded") !== "true") await click(toggle);
  return card(id);
}
