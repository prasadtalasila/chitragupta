import { EditorView } from "@codemirror/view";
import { vi } from "vitest";

import * as client from "@/api/client";
import { getSources, recheckSources, runSupport } from "@/api/sources";
import { buffers } from "@/editor/buffers";
import DraftEditor from "@/editor/DraftEditor.vue";

import { answer } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT, sources, TEXT } from "./sources-data";
import { GATE, style } from "./style-cards-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

export function server() {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: TEXT, expect: "e".repeat(64) });
      if (path === "/api/draft/text") return answer({ draft: DRAFT, expect: "f".repeat(64), snapshot: null, gate: GATE, agent_bound: false });
      if (path.startsWith("/api/draft/style?")) return answer(style([]));
      return new Promise(() => undefined);
    }),
  );
}

export function deferred() {
  let done!: () => void;
  let fail!: (error: unknown) => void;
  const promise = new Promise<void>((resolve, reject) => {
    done = resolve;
    fail = reject;
  });
  return { promise, done, fail };
}

export const row = (citekey: string) => [...document.querySelectorAll<HTMLElement>("[data-source-card]")].find((found) => found.textContent!.includes(citekey))!;
export const shown = () => [...document.querySelectorAll<HTMLElement>("[data-source-card]")].map((found) => found.querySelector("[data-row-toggle] .truncate")!.textContent!.trim());
export const text = (found: Element | null = document.body) => found!.textContent!.replace(/\s+/g, " ").trim();
export const buttons = (within: Element) => [...within.querySelectorAll("button")].map((found) => found.textContent!.trim());
export const button = (within: Element, name: string) => [...within.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent!.trim() === name)!;
export const chips = () => [...document.querySelectorAll(`[aria-label="Sources"] [data-chip]`)].map((found) => text(found));

export async function click(target: HTMLElement): Promise<void> {
  target.click();
  await settle();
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
  sessionStorage.setItem("chitragupta.token", "t");
  vi.stubGlobal("innerWidth", 1440);
  client.adoptToken(window);
  server();
  vi.mocked(getSources).mockImplementation(async () => sources());
  vi.mocked(recheckSources).mockResolvedValue();
  vi.mocked(runSupport).mockResolvedValue();
}

export function tearDown(): void {
  unmountAll();
  buffers.clear();
  localStorage.clear();
  vi.clearAllMocks();
  vi.useRealTimers();
  vi.unstubAllGlobals();
}
