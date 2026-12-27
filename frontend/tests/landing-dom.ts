import { flushPromises } from "@vue/test-utils";
import { expect, vi } from "vitest";
import { nextTick } from "vue";

import * as client from "@/api/client";
import { statusValidator } from "@/api/steps";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";

import { SESSION } from "./agent-dom";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { landingServer } from "./landing-data";

const FORBIDDEN = /#\d|\bissue\b|\bPR\b|pull request/i;

export async function settle() {
  await flushPromises();
  await nextTick();
  await new Promise((done) => requestAnimationFrame(done));
  await flushPromises();
}

export function text(): string {
  return document.body.textContent?.replace(/\s+/g, " ") ?? "";
}

function named(): string[] {
  return [...document.querySelectorAll("[aria-label], [title]")].flatMap((found) => [found.getAttribute("aria-label") ?? "", found.getAttribute("title") ?? ""]);
}

export function expectNoNumberedReference(): void {
  for (const said of [text(), ...named()]) expect(said).not.toMatch(FORBIDDEN);
}

export function button(name: string): HTMLButtonElement {
  return [...document.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name || found.getAttribute("aria-label") === name) as HTMLButtonElement;
}

export function treeLabels(): string[] {
  return [...document.querySelectorAll<HTMLElement>('[role="treeitem"]')].map((found) => found.querySelector("[data-part=label]")!.textContent!.trim());
}

export function treeItem(label: string): HTMLElement {
  return [...document.querySelectorAll<HTMLElement>('[role="treeitem"]')].find((found) => found.querySelector("[data-part=label]")!.textContent!.trim() === label) as HTMLElement;
}

export function tab(name: string): HTMLElement {
  return [...document.querySelectorAll<HTMLElement>('[role="tab"]')].find((found) => found.textContent?.trim() === name) as HTMLElement;
}

export async function choose(name: string) {
  tab(name).dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
  await settle();
}

export function stubLanding(): ReturnType<typeof stubResizeObserver> {
  localStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "7.7.9", min_passage_chars: 0 });
  return stubResizeObserver();
}

export async function landingAt(observer: ReturnType<typeof stubResizeObserver>, width = 1440, plan: Parameters<typeof landingServer>[0] = {}, at = "/") {
  const fetcher = landingServer(plan);
  await Promise.all([statusValidator(), import("@/screens/DraftWorkspace.vue")]);
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, width);
  useAgentStore().$patch({ session: { ...SESSION } });
  await settle();
  return { ...mounted, fetcher };
}
