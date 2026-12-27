import { vi } from "vitest";

import * as client from "@/api/client";
import { DELAY } from "@/search/schedule";
import AppShell from "@/shell/AppShell.vue";

import { explorerServer } from "./explorer-data";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./paper-dom";

let observer: ReturnType<typeof stubResizeObserver>;

export function prepare(): void {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1200, height: 600, top: 0, bottom: 600 } as DOMRect);
  HTMLElement.prototype.scrollTo = vi.fn();
  Object.defineProperty(HTMLElement.prototype, "clientHeight", { configurable: true, get: () => 600 });
}

export async function rested(ms = DELAY) {
  await vi.advanceTimersByTimeAsync(ms);
  await vi.dynamicImportSettled();
  await settle();
}

export function resize(width: number): void {
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
}

export async function explorerAt(width = 1440, at = "/corpus", plan: Parameters<typeof explorerServer>[0] = {}) {
  const fetcher = explorerServer(plan);
  const mounted = await mountWithApp(AppShell, {}, at);
  resize(width);
  await rested();
  return { ...mounted, fetcher };
}

export function grid(): HTMLElement {
  return document.querySelector("[data-results-grid]") as HTMLElement;
}

export function row(citekey: string): HTMLElement {
  return document.querySelector(`[data-results-grid] [data-citekey="${citekey}"]`) as HTMLElement;
}

export function title(citekey: string): HTMLAnchorElement {
  return row(citekey).querySelector("a") as HTMLAnchorElement;
}

export function popup(): HTMLElement | null {
  return document.querySelector("[data-detail-popup]");
}

export function button(name: string, root: ParentNode = document): HTMLButtonElement {
  return [...root.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name || found.getAttribute("aria-label") === name) as HTMLButtonElement;
}

export const reading = () => popup()?.getAttribute("data-reading") ?? null;
export const close = () => button("Close", popup()!).click();

export async function listAt(path: string, width = 1440) {
  const mounted = await explorerAt(width, path);
  const position = () => mounted.router.options.history.state.position as number;
  const start = position();
  return { ...mounted, place: () => ({ path: mounted.router.currentRoute.value.fullPath, on: position() - start }) };
}

export async function until(check: () => void) {
  await vi.waitFor(check);
  await rested();
}
