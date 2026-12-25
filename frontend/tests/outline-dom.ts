import { afterEach, beforeEach, expect, vi } from "vitest";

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
  vi.useRealTimers();
});

export async function split(left: "paper" | "retrieval" = "paper", width = 1000, query = "") {
  const changed = vi.fn();
  const mounted = await mountWithApp(OutlineSplit, { draft: SURVEY, left, onChanged: changed }, `/drafts/survey?step=outline${query}`);
  const layout = useLayoutStore();
  layout.setScreen("draft");
  layout.setWidth(1440);
  observer.resize(document.querySelector("[data-split]")!, width);
  await vi.dynamicImportSettled();
  await settle();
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

export async function searched(): Promise<void> {
  await split("retrieval", 1000, `&section=${encodeURIComponent(FIRST)}`);
  await vi.waitFor(() => expect(document.querySelector<HTMLInputElement>("#retrieval-query")!.value).toBe("digital twin definition"));
  (document.querySelector("[data-retrieval-form] button[type=submit]") as HTMLButtonElement).click();
  await vi.waitFor(() => expect(hits()).toHaveLength(3));
}

export function typeQuery(words: string): void {
  const box = document.querySelector<HTMLInputElement>("#retrieval-query")!;
  box.value = words;
  box.dispatchEvent(new Event("input"));
}
