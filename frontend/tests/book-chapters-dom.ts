import { afterEach, beforeEach, expect, vi } from "vitest";

import AppShell from "@/shell/AppShell.vue";

import { BOOK, bookServer, type BookPlan, GATED_OK, stepsOf, tablePipeline } from "./book-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";

let observer: ReturnType<typeof stubResizeObserver>;

export function useChaptersScreen(): void {
  beforeEach(() => {
    observer = stubLanding();
  });
  afterEach(unmountAll);
}

export function restart(): void {
  unmountAll();
  observer = stubLanding();
}

export const draft = (id: string) => `content/drafts/twin-basics/${id}.md`;
export const STEPS = {
  [draft("ch-vocabulary")]: stepsOf(draft("ch-vocabulary")),
  [draft("ch-staleness")]: stepsOf(draft("ch-staleness")),
  [draft("ch-sync")]: stepsOf(draft("ch-sync"), { agenda: null }),
  [draft("ch-math")]: stepsOf(draft("ch-math"), { gate: { ...GATED_OK, ok: false, path: draft("ch-math") } }),
  [draft("ch-intro")]: stepsOf(draft("ch-intro")),
};

export async function chaptersAt(plan: BookPlan = {}, query = "?stop=chapters", width = 1440) {
  const fetcher = bookServer({ pipeline: tablePipeline(), steps: STEPS, ...plan });
  const mounted = await mountWithApp(AppShell, {}, `/book/${BOOK}${query}`);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  for (let round = 0; round < 3; round++) {
    await vi.dynamicImportSettled();
    await settle();
  }
  return { ...mounted, fetcher };
}

export function row(id: string): HTMLElement {
  return document.querySelector(`[data-chapter="${id}"]`) as HTMLElement;
}

export function cells(id: string): string[] {
  return [...row(id).children].map((cell) => cell.textContent!.replace(/\s+/g, " ").trim());
}

export function press(root: ParentNode, selector: string): void {
  (root.querySelector(selector) as HTMLElement).click();
}

export function tick(id: string): void {
  (row(id).querySelector('input[type="checkbox"]') as HTMLInputElement).click();
}

export function dialog(): HTMLElement {
  return document.querySelector("[data-confirm-write]") as HTMLElement;
}

export function result(): string {
  return document.querySelector("[data-book-result]")?.textContent?.replace(/\s+/g, " ") ?? "";
}

export function posted(fetcher: ReturnType<typeof bookServer>, path: string): unknown[] {
  return (fetcher.mock.calls as unknown as [string, RequestInit][]).filter(([found]) => found === path).map(([, init]) => JSON.parse(String(init.body)));
}

export async function confirmed(): Promise<void> {
  await vi.waitFor(() => expect((dialog()?.querySelector("[data-confirm-go]") as HTMLButtonElement | null)?.disabled).toBe(false));
  press(dialog(), "[data-confirm-go]");
}

export async function more(id: string, item: string): Promise<void> {
  press(row(id), "[data-chapter-more]");
  await vi.waitFor(() => expect(document.querySelector(`[data-item="${item}"]`)).not.toBeNull());
  (document.querySelector(`[data-item="${item}"]`) as HTMLElement).click();
  await settle();
}

