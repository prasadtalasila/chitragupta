import { afterEach, beforeEach, expect, vi } from "vitest";
import { h } from "vue";

import type { StepsEntry } from "@/api/generated/draft/dossier/status";
import ConfirmWrite from "@/authored/ConfirmWrite.vue";

import { buffers } from "@/editor/buffers";
import OutlineSplit from "@/outline/OutlineSplit.vue";
import { useLayoutStore } from "@/stores/layout";

import { OVERVIEW } from "./corpus-data";
import { expectFolded, mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { FIRST, SURVEY } from "./outline-data";
import { articles, settle, stubPage } from "./paper-dom";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

export let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  stubPage();
  observer = stubResizeObserver();
});

afterEach(() => {
  expectFolded();
  unmountAll();
  buffers.clear();
  vi.useRealTimers();
});

export function toggle(): HTMLButtonElement {
  return document.querySelector<HTMLButtonElement>("[data-retrieval-toggle]")!;
}

export function retrieval(): HTMLElement | null {
  return document.querySelector<HTMLElement>("[data-retrieval-pane]");
}

// `shown`: Retrieval closed, or open on one of its two tabs.
export async function split(shown: "closed" | "search" | "paper" = "paper", width = 1000, query = "", entry: StepsEntry | null = null) {
  const changed = vi.fn();
  const page = { setup: () => () => [h(OutlineSplit, { draft: SURVEY, entry, onChanged: changed }), h(ConfirmWrite)] };
  const mounted = await mountWithApp(page, {}, `/drafts/survey?step=outline${shown === "closed" ? "" : "&retrieval=open"}${query}`);
  const layout = useLayoutStore();
  layout.setScreen("draft");
  layout.setWidth(1440);
  observer.resize(document.querySelector("[data-outline-page]")!, width);
  await vi.dynamicImportSettled();
  await settle();
  if (shown === "paper") {
    document.querySelector('[data-retrieval-tab="paper"]')!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
    await settle();
  }
  return { ...mounted, changed };
}

export function sections(): HTMLButtonElement[] {
  return [...document.querySelectorAll<HTMLButtonElement>("[data-section]")];
}

export function pickNamed(): HTMLButtonElement | null {
  return document.querySelector<HTMLButtonElement>("[data-pick]");
}

export async function choosePaper(): Promise<void> {
  vi.useFakeTimers();
  const box = document.querySelector<HTMLInputElement>('[aria-label="Find a paper"]')!;
  box.value = "twin";
  box.dispatchEvent(new Event("input"));
  await vi.advanceTimersByTimeAsync(300);
  vi.useRealTimers();
  await settle();
  document.querySelector<HTMLButtonElement>(`[data-choose-paper][data-citekey="${OVERVIEW}"]`)!.click();
  await vi.dynamicImportSettled();
  await settle();
  articles()[1]!.click();
  await settle();
}

export function hits(): HTMLElement[] {
  return [...document.querySelectorAll<HTMLElement>("[data-hit]")];
}

export async function searched() {
  const mounted = await split("search", 1000, `&section=${encodeURIComponent(FIRST)}`);
  await vi.waitFor(() => expect(document.querySelector<HTMLInputElement>("#retrieval-query")!.value).toBe("digital twin definition"));
  (document.querySelector("[data-retrieval-form] button[type=submit]") as HTMLButtonElement).click();
  await vi.waitFor(() => expect(hits()).toHaveLength(3));
  return mounted;
}

export function typeQuery(words: string): void {
  const box = document.querySelector<HTMLInputElement>("#retrieval-query")!;
  box.value = words;
  box.dispatchEvent(new Event("input"));
}

export function submit(): void {
  document.querySelector("[data-retrieval-form]")!.dispatchEvent(new Event("submit"));
}

export function tab(words: string): HTMLElement {
  return [...document.querySelectorAll<HTMLElement>('[role="tab"]')].find((found) => found.textContent!.trim() === words)!;
}

export async function open(words: string): Promise<void> {
  tab(words).dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
  await settle();
}

export async function press(): Promise<void> {
  toggle().focus();
  toggle().click();
  await vi.dynamicImportSettled();
  await settle();
}

export async function showAs(view: string): Promise<void> {
  document.querySelector<HTMLButtonElement>(`[data-outline-view="${view}"]`)!.click();
  await vi.dynamicImportSettled();
  await settle();
}
