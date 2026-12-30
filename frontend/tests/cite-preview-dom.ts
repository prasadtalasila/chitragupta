import { expect, vi } from "vitest";
import { type Component, h, onMounted, provide, reactive, type Ref, ref, shallowRef } from "vue";

import type { CitedSentence, SourceCard, SourcesPayload } from "@/api/generated/review/sources";
import { getSources, recheckSources } from "@/api/sources";
import CitePreview from "@/cards/sources/CitePreview.vue";
import { type PreviewHost, useCiteHost } from "@/cards/sources/citeHost";
import type { Spans } from "@/cards/placed";
import { SOURCES, type SourcesContext, sourcesContext } from "@/cards/sources/context";
import SeeSource from "@/cards/sources/SeeSource.vue";
import { readSpans } from "@/cards/readSpans";
import { useSearchKeys } from "@/composables/useSearchKeys";
import { useShortcuts } from "@/composables/useShortcuts";
import { CITE } from "@/document/cited";
import MarkdownRead from "@/document/MarkdownRead.vue";

import { withToken } from "./agent-server";
import { cited, type Drawn, drawn, KNOWN } from "./cited-grid";
import { answer, ledgerAnswer } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { OVERVIEW, PAPERS } from "./paper-dom";
import { CARDS, DRAFT, OPENED, sources, TEXT } from "./sources-data";

export const PLACED: CitedSentence[] = cited(TEXT, ...CARDS.map((card): [string, string, string] => [`@${card.citekey}`, card.citekey, card.key]));

export interface Page {
  host: PreviewHost;
  context: SourcesContext;
  source: { draft: string; expect: string; enabled: boolean; reads: number; revision: number };
  workspace: ReturnType<typeof vi.fn>;
  scroller: Ref<HTMLElement | null>;
}

export function begin(): void {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  withToken();
  stubResizeObserver();
  serve();
}

export function end(): void {
  unmountAll();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
}

export function serve(ledger: (path: string) => Promise<unknown> = (path) => answer(ledgerAnswer(path))): ReturnType<typeof vi.fn> {
  const fetcher = vi.fn((path: string) => (path.startsWith("/api/paper") ? answer({ ...PAPERS[OVERVIEW], citekey: new URL(path, "http://x").searchParams.get("citekey") }) : ledger(path)));
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}

export function answering(fields: Partial<SourcesPayload> = {}): void {
  vi.mocked(getSources).mockImplementation(async () => sources({ sentences: PLACED, ...fields }));
  vi.mocked(recheckSources).mockResolvedValue();
}

async function mounted(spans: Spans, revision: Ref<number>, body: Component | null, enabled: boolean, outdated?: () => void): Promise<Page> {
  let page!: Page;
  const workspace = vi.fn();
  await mountWithApp({
    setup() {
      const scroller = shallowRef<HTMLElement | null>(null);
      const source = reactive({ draft: DRAFT, editor: spans, revision, saves: 0, reads: 1, enabled, expect: OPENED, eager: false, outdated });
      const context = sourcesContext(source);
      const host = useCiteHost(context, () => scroller.value);
      provide(SOURCES, context);
      provide(CITE, host);
      page = { host, context, source, workspace, scroller };
      const keys = useSearchKeys();
      useShortcuts((action) => action === "escape" && keys.escape());
      onMounted(() => (scroller.value = document.querySelector<HTMLElement>("[data-scroller]")));
      return () =>
        h("div", { "data-pane": "paper", tabindex: -1, onKeydown: workspace }, [
          h("textarea", { id: "elsewhere" }),
          h("div", { "data-scroller": "" }, body ? [h(body)] : []),
          h(SeeSource),
          h(CitePreview, { host }),
        ]);
    },
  });
  await settle();
  return page;
}

export function reading(fields: Partial<SourcesPayload> = {}, enabled = true): Promise<Page> {
  answering(fields);
  const { revision, spans } = readSpans(() => undefined);
  return mounted(spans, revision, { render: () => h(MarkdownRead, { draft: DRAFT, text: TEXT, unknown: [] }) }, enabled, () => undefined);
}

export async function editing(text = TEXT, sentences = PLACED, fields: Partial<SourcesPayload> = {}): Promise<Page & { edit: Drawn }> {
  answering({ sentences, ...fields });
  const edit = drawn(text);
  const page = await mounted(edit.made, ref(0), null, true);
  edit.made.cite(sentences, KNOWN);
  const { pointCard, leave, openCard, close } = page.host;
  edit.made.onCite({ point: pointCard, leave, open: openCard, typed: close });
  return { ...page, edit };
}

export const withCard = (citekey: string, fields: Partial<SourceCard>): Partial<SourcesPayload> => ({ cards: CARDS.map((card) => (card.citekey === citekey ? { ...card, ...fields } : card)) });

export async function pass(ms: number): Promise<void> {
  await vi.advanceTimersByTimeAsync(ms);
  await settle();
}

export const chip = (citekey: string) => document.querySelector<HTMLElement>(`.draft-cite[data-citekey="${citekey}"]`)!;
export const keyButton = (citekey: string) => chip(citekey).querySelector("button")!;
export const preview = () => document.querySelector<HTMLElement>("[data-cite-preview]");
export const part = (name: string) => preview()?.querySelector(`[data-preview-${name}]`)?.textContent!.replace(/\s+/g, " ").trim() ?? null;
export const openPaper = () => preview()!.querySelector<HTMLButtonElement>("button");
export const overlay = () => document.querySelector<HTMLElement>("[data-source-overlay]");
export const reason = () => overlay()!.querySelector("[data-reason-says]")?.textContent;

let moved = 0;
document.dispatchEvent(new MouseEvent("pointermove", { screenX: -1 }));

// Each at a place of its own on the screen, unless it is given one.
export function fire(target: EventTarget, type: string, init: PointerEventInit = {}): PointerEvent {
  const event = new PointerEvent(type, { bubbles: type !== "pointerleave", cancelable: true, pointerType: "mouse", screenX: ++moved, ...init });
  target.dispatchEvent(event);
  return event;
}

export async function hover(citekey: string): Promise<void> {
  fire(chip(citekey), "pointerover");
  await pass(350);
}

export function tap(target: Element): void {
  const touch = (type: string, on: Element, bubbles = true) => on.dispatchEvent(new PointerEvent(type, { bubbles, cancelable: true, pointerType: "touch" }));
  const box = target.closest("[data-cite-preview]");
  if (box) touch("pointerenter", box, false);
  touch("pointerdown", target);
  touch("pointerup", target);
  if (box) touch("pointerleave", box, false);
}

export const away = () => fire(document.querySelector("[data-read]")!, "pointerleave");

export async function opened(): Promise<HTMLElement> {
  await vi.waitFor(() => expect(overlay()?.querySelector("[data-reason-says], [data-gone]")).toBeTruthy());
  return overlay()!;
}

// The cards read again, as an accept elsewhere has them.
export async function reread(context: SourcesContext, fields: Partial<SourcesPayload>): Promise<void> {
  answering(fields);
  await context.unaccept([]);
  await settle();
}

export function press(key: string, target: Element = document.activeElement!): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true });
  target.dispatchEvent(event);
  return event;
}
