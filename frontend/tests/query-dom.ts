import { vi } from "vitest";

import { applyEvent, type Conversation } from "@/agent/reduce";
import * as client from "@/api/client";
import type { AgentEvent } from "@/api/generated/webapp/agent-event";
import AppShell from "@/shell/AppShell.vue";
import { useAgentStore } from "@/stores/agent";
import { useConnectionStore } from "@/stores/connection";

import { SESSION } from "./agent-dom";
import { answer } from "./corpus-data";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { QUERY, queryServer, SAVED_ID, savedList, savedQuery, savedRow, SYNC } from "./query-data";

export const LIVE = "0123456789abcdef";
export const OPENED = `/corpus/query?q=${QUERY}&saved=${SAVED_ID}`;

type Routes = Parameters<typeof queryServer>[0];

let observer: ReturnType<typeof stubResizeObserver>;
export const written = vi.fn();

export function stubQueryPage(): void {
  localStorage.clear();
  sessionStorage.clear();
  sessionStorage.setItem("chitragupta.token", "t");
  client.adoptToken(window);
  observer = stubResizeObserver();
  written.mockReset().mockResolvedValue(undefined);
  Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: written } });
  vi.spyOn(client, "getStatus").mockResolvedValue({ project: "demo", version: "9.0.0", min_passage_chars: 0 });
}

export async function rested() {
  await vi.dynamicImportSettled();
  await settle();
  await vi.dynamicImportSettled();
  await settle();
}

export async function queryAt(at: string, routes: Routes = {}) {
  const fetcher = queryServer({ save: () => answer(savedQuery()), copy: () => answer({ text: "copied text" }), show: () => answer(savedQuery()), list: () => answer(savedList([savedRow(SAVED_ID)])), ...routes });
  const mounted = await mountWithApp(AppShell, {}, at);
  observer.resize(document.querySelector("body [data-tier]") as HTMLElement, 1440);
  useAgentStore().$patch({ session: { ...SESSION } });
  useConnectionStore().link = "connected";
  await rested();
  return { ...mounted, fetcher };
}

export function page(): HTMLElement {
  return document.querySelector("[data-query-page]")!;
}

export function words(selector: string): string[] {
  return [...page().querySelectorAll(selector)].map((found) => found.textContent!.replace(/\s+/g, " ").trim());
}

export function button(name: string, within: ParentNode = page()): HTMLButtonElement {
  return [...within.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name)!;
}

export async function press(name: string, within: ParentNode = page()): Promise<void> {
  button(name, within).click();
  await rested();
}

export async function tell(fields: Record<string, unknown>): Promise<void> {
  const given = [{ citekey: SYNC, kind: "passage", index: 11, digest: "1".repeat(64) }];
  const event = { kind: "summary", seq: Math.floor(performance.now() * 1000), agent: null, id: LIVE, state: "done", query: QUERY, mode: "keyword", collection: null, given, text: "Twins drift.", check: { words: 2, limit: 200, too_long: false, unknown: [] }, why: null, saved: null, ...fields };
  applyEvent(useAgentStore().$state as Conversation, event as AgentEvent);
  await settle();
}
