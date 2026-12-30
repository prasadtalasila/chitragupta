import { EditorView } from "@codemirror/view";
import { mount } from "@vue/test-utils";
import type { Pinia } from "pinia";
import { vi } from "vitest";
import { h } from "vue";
import type { Router } from "vue-router";

import * as client from "@/api/client";
import type { SectionEntry } from "@/api/generated/draft/dossier/sections";
import { getSources, recheckSources, runSupport } from "@/api/sources";
import { TooltipProvider } from "@/components/ui/tooltip";
import { buffers } from "@/editor/buffers";
import DraftEditor from "@/editor/DraftEditor.vue";

import { answer } from "./corpus-data";
import { expectFolded, mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { CARDS, DRAFT, OPENED, sources, TEXT } from "./sources-data";
import { GATE, style } from "./style-cards-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

// The draft on disk and its provenance report as the review index reports it; a test moves them to stand for a
// change made elsewhere.
const FIRST = { modified: "2026-12-14T00:00:00Z", stale: false, text: TEXT, expect: OPENED, sections: [] as SectionEntry[] };
export const disk = { ...FIRST };

function reviewFiles() {
  const report = { kind: "provenance", md: "p.md", json: "p.json", modified: disk.modified, read: null, answers: null, stale: disk.stale };
  return { draft: DRAFT, folder: "content/review/dt-overview", reports: [report, { kind: "support", md: null, json: null, modified: null, read: null, answers: null, stale: false }, { ...report, kind: "uncited" }, { ...report, kind: "verbatim" }] };
}

export function server() {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: disk.text, expect: disk.expect });
      if (path === "/api/draft/text") return answer({ draft: DRAFT, expect: "f".repeat(64), snapshot: null, gate: GATE, agent_bound: false });
      if (path.startsWith("/api/draft/style?")) return answer(style([]));
      if (path.startsWith("/api/review/files?")) return answer(reviewFiles());
      if (path.startsWith("/api/draft/dossier/sections?")) return answer({ verb: "draft dossier sections", command: "c", version: "1", draft: DRAFT, citekeys: false, sections: disk.sections, table: null, written: null, unattributed: [], recorded: [], notes: [] });
      return new Promise(() => undefined);
    }),
  );
}

export const FULL = new client.Refusal("queue_full", "", { reason: "queue_full", message: "The queue of slow commands is full (10 running or waiting), so this request did not run. Ask again once one of them has answered.", exit_code: 1 });

export function deferred() {
  let done!: () => void;
  let fail!: (error: unknown) => void;
  const promise = new Promise<void>((resolve, reject) => {
    done = resolve;
    fail = reject;
  });
  return { promise, done, fail };
}

const isOf = (found: HTMLElement, citekey: string) => found.textContent!.includes(citekey) || CARDS.some((one) => one.citekey === citekey && found.dataset.sourceCard!.startsWith(`${one.id}:`));
export const row = (citekey: string, within: ParentNode = document) => [...within.querySelectorAll<HTMLElement>("[data-source-card]")].find((found) => isOf(found, citekey))!;
export const shown = () => [...document.querySelectorAll<HTMLElement>("[data-source-card]")].map((found) => found.querySelector("[data-row-toggle] .truncate, [data-settled]")!.textContent!.trim());
export const text = (found: Element | null = document.body) => found!.textContent!.replace(/\s+/g, " ").trim();
export const buttons = (within: Element) => [...within.querySelectorAll('button:not([aria-label="Hide for now"])')].map((found) => found.textContent!.trim());
export const button = (within: Element, name: string) => [...within.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent!.trim() === name)!;
export const chips = () => [...document.querySelectorAll(`[aria-label="Sources"] [data-chip]`)].map((found) => text(found));

export async function click(target: HTMLElement): Promise<void> {
  target.click();
  await settle();
}

export const MENU = "[data-cards-menu]";

export async function menu(): Promise<HTMLElement> {
  if (!document.querySelector(MENU)) await click(document.querySelector<HTMLElement>("[data-cards-filters-toggle]")!);
  return document.querySelector<HTMLElement>(MENU)!;
}

export async function section(type: string): Promise<HTMLElement> {
  return (await menu()).querySelector<HTMLElement>(`[data-menu-section="${type}"]`)!;
}

export async function chip(key: string, type = "Sources"): Promise<void> {
  await click((await section(type)).querySelector<HTMLElement>(`[data-chip="${key}"]`)!);
}

export async function open(citekey: string): Promise<HTMLElement> {
  const toggle = row(citekey).querySelector<HTMLElement>("[data-row-toggle]")!;
  if (toggle.getAttribute("aria-expanded") !== "true") await click(toggle);
  return row(citekey);
}

export async function opened(props: Record<string, unknown> = { draft: DRAFT }) {
  const mounted = await mountWithApp(DraftEditor, props);
  await settle();
  return mounted;
}

export function view(): EditorView {
  return EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
}

export function setUp(): void {
  Object.assign(disk, FIRST);
  sessionStorage.setItem("chitragupta.token", "t");
  vi.stubGlobal("innerWidth", 1440);
  client.adoptToken(window);
  server();
  vi.mocked(getSources).mockImplementation(async () => sources());
  vi.mocked(recheckSources).mockResolvedValue();
  vi.mocked(runSupport).mockResolvedValue();
}

export function tearDown(): void {
  expectFolded();
  unmountAll();
  buffers.clear();
  localStorage.clear();
  vi.clearAllMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
}

// The editor closed and opened again in the same page: what the page's stores hold outlives it.
export async function reopened(pinia: Pinia, router: Router) {
  const wrapper = mount({ render: () => h(TooltipProvider, () => h(DraftEditor, { draft: DRAFT })) }, { attachTo: document.body, global: { plugins: [pinia, router] } });
  await settle();
  return wrapper;
}
