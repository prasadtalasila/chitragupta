import { flushPromises } from "@vue/test-utils";
import { vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import AppShell from "@/shell/AppShell.vue";
import { useShellStore } from "@/stores/shell";
import { useTopicsStore } from "@/stores/topics";

import { mountWithApp, stubResizeObserver } from "./helpers";
import { made, pane, topicsServer } from "./topics-fixture";

let observer: ReturnType<typeof stubResizeObserver>;

export function prepare(): void {
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  made.length = 0;
  Object.assign(pane, { width: 900, height: 700 });
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "8.7.0", min_passage_chars: 0 });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockReturnValue({ width: 1200, height: 600, top: 0, bottom: 600 } as DOMRect);
}

export async function settled() {
  for (let round = 0; round < 3; round += 1) {
    await flushPromises();
    await vi.dynamicImportSettled();
    await nextTick();
  }
}

export function resize(width: number): void {
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
}

export async function pageAt(at: string, width = 1440, server = topicsServer) {
  const fetched = server();
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  await settled();
  return { ...mounted, fetched };
}

export async function topicsAt(at = "/corpus/topics/table", width = 1440, server = topicsServer) {
  return { ...(await pageAt(at, width, server)), topics: useTopicsStore() };
}

export function heading(): string {
  return document.querySelector("[data-screen-heading]")?.textContent ?? "";
}

export function popup(): HTMLElement | null {
  return document.querySelector("[data-detail-popup]");
}

export function chosen(): string | undefined {
  return popup()?.getAttribute("aria-label") ?? undefined;
}

export function groups(): string[] {
  return [...document.querySelectorAll("[data-topic-table] tbody")].map((body) => body.getAttribute("data-group") as string);
}

export function rows(): string[] {
  return [...document.querySelectorAll("[data-topic-row]")].map((row) => row.getAttribute("data-label") as string);
}

export function button(name: string, root: ParentNode = document): HTMLButtonElement {
  return [...root.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name) as HTMLButtonElement;
}

export async function click(target: HTMLElement) {
  target.click();
  await settled();
}

export async function switchTo(view: "table" | "graph" | "path" | "disagreements") {
  if (view !== "disagreements" && !document.querySelector('[data-topics-view="disagreements"]')) return click(document.querySelector(`[data-view-bar] [data-view-id="topics-${view}"]`) as HTMLElement);
  const entry = view === "disagreements" ? view : "topics";
  useShellStore().lastView[entry] = `topics-${view}`;
  await nextTick();
  await click(document.querySelector(`[data-corpus-menu] [data-view-id="${entry}"]`) as HTMLElement);
}

export function groupsButton(): HTMLElement {
  return document.querySelector('[data-picker="Groups"]') as HTMLElement;
}

export async function openGroups() {
  if (!document.querySelector("#topic-groups")) await click(groupsButton());
}

export async function slide(to: number, release = true) {
  await openGroups();
  const slider = document.querySelector("#topic-groups") as HTMLInputElement;
  slider.value = String(to);
  slider.dispatchEvent(new Event("input"));
  if (release) slider.dispatchEvent(new Event("change"));
  await settled();
}

export function readout(): string {
  return groupsButton().textContent?.trim() ?? "";
}
