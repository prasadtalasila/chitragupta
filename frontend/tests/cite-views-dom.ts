import { EditorView } from "@codemirror/view";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { vi } from "vitest";
import { h, ref } from "vue";

import type { CitedSentence, SourceCard, SourcesPayload } from "@/api/generated/review/sources";
import { getSources, recheckSources } from "@/api/sources";
import { buffers } from "@/editor/buffers";
import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import type { Mode } from "@/workspace/modes";

import { withToken } from "./agent-server";
import data from "./cited-data.json";
import { overlay, pass } from "./cite-preview-dom";
import { cited, gridded } from "./cited-grid";
import { answer, ledgerAnswer, SYNC } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { OPENED, SAVED, sources } from "./sources-data";
import { GATE, style } from "./style-cards-data";

const evidence = (index: number) => `Evidence for citation ${index}.`;

// A card, matched to a page of its own, for each citation.
function sample(name: string, text: string, sentences: CitedSentence[]) {
  const cards = sentences.flatMap(({ span, citekeys }) => citekeys.map(({ citekey, card, places }) => ({ span, citekey, key: card, line: places[0]!.line })));
  return { draft: `content/drafts/dt-overview/${name}`, text, sentences, cards: cards.map((card, index) => cardAt(index, card)) };
}

export function cardAt(index: number, found: Pick<SourceCard, "span" | "citekey" | "key" | "line">): SourceCard {
  const text = evidence(index);
  const passage = { page: index + 1, text, digest: createHash("sha256").update(text).digest("hex"), index, count: 100 };
  return { ...found, id: found.key.split(":")[0]!, claim: "c", band: "supported", state: "supported", passage, support: null, note: null, agenda_ids: [], accepted_ids: [] };
}

const FILE = "docs/examples/sample-project/content/drafts/dt-overview/survey.md";
export const SURVEY = sample("survey.md", readFileSync(`../${FILE}`, "utf8"), (data as unknown as Record<string, CitedSentence[]>)[FILE]!);
// Short: with no layout, CodeMirror draws only the first lines.
const TEX = `\\section{Trust}\n\nTwins drift \\citep{${SYNC}}. Twins lag\nby hours \\citep{${SYNC}}.\n`;
export const CHAPTER = sample("trust-chapter.tex", TEX, cited(TEX, [SYNC, SYNC, "first"], [SYNC, SYNC, "second"]));
export type Sample = typeof SURVEY;

const SCOPE = "# Scope\n\nTwins drift [@sample_dt_sync_2023].\n";

let observer: ReturnType<typeof stubResizeObserver>;

export function begin({ draft, text }: Sample = SURVEY): void {
  vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
  withToken();
  observer = stubResizeObserver();
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(200);
  vi.spyOn(HTMLElement.prototype, "clientHeight", "get").mockReturnValue(200);
  const passages = Array.from({ length: 100 }, (_, index) => ({ page: index + 1, label: "text", text: evidence(index), quotable: true }));
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
      if (path.startsWith("/api/paper?")) return answer({ citekey: new URL(path, "http://x").searchParams.get("citekey"), title: "t", status: "parsed", source: "docling", reason: null, passages });
      if (path.startsWith("/api/draft/text?")) return answer({ draft, text, expect: OPENED });
      if (path === "/api/draft/text") return answer({ draft, expect: SAVED, snapshot: null, gate: GATE, agent_bound: false });
      if (path.startsWith("/api/draft/style?")) return answer(style([]));
      if (path.startsWith("/api/draft/dossier/file?")) return answer({ draft, name: "scope.md", text: SCOPE, expect: OPENED, editable: true });
      return new Promise(() => undefined);
    }),
  );
}

export function end(): void {
  unmountAll();
  buffers.clear();
  localStorage.clear();
  vi.useRealTimers();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
}

export function answering({ draft, sentences, cards }: Sample, fields: Partial<SourcesPayload> = {}): void {
  vi.mocked(getSources).mockImplementation(async () => sources({ draft, sentences, cards, ...fields }));
  vi.mocked(recheckSources).mockResolvedValue();
}

export async function shownIn(start: Mode, from: Sample = SURVEY, fields: Partial<SourcesPayload> = {}, props: Record<string, unknown> = {}) {
  answering(from, fields);
  const mode = ref<Mode>(start);
  await mountWithApp({ setup: () => () => h(DraftDocument, { draft: from.draft, mode: mode.value, onMode: (next: Mode) => (mode.value = next), ...props }) });
  useLayoutStore().setScreen("draft");
  useLayoutStore().setWidth(1440);
  observer.resize(document.querySelector("[data-document]")!.parentElement!, 1200);
  for (const side of [start !== "edit" && "[data-read-side] [data-read]", start !== "read" && "[data-edit-side] .cm-editor"]) {
    if (side) await vi.waitFor(() => { if (!document.querySelector(side)) throw new Error(`no ${side}`); });
  }
  await pass(0);
  await pass(0);
  return mode;
}

export const chipAt = (line: number, column: number) => document.querySelector<HTMLElement>(`[data-read-side] .draft-cite[data-at="${line}:${column}"]`)!;
export const editor = () => gridded(EditorView.findFromDOM(document.querySelector("[data-edit-side] .cm-editor") as HTMLElement)!);
export const saveNow = () => document.querySelector<HTMLElement>("[data-editor-save]")!.click();

// As the browser reports an element that is no longer drawn, or is again.
export async function sized(selector: string, width: number): Promise<void> {
  observer.resize(document.querySelector(selector)!, width);
  await pass(0);
}

export async function matched(): Promise<string> {
  await vi.waitFor(() => {
    if (!overlay()?.querySelector("[data-matched]")) throw new Error("no matched passage");
  });
  const found = overlay()!.querySelector("[data-matched]")!;
  return found.closest("article")!.textContent!.replace(/\s+/g, " ").trim();
}

export function held(): { promise: Promise<void>; resolve: () => void } {
  let resolve!: () => void;
  const promise = new Promise<void>((done) => (resolve = done));
  return { promise, resolve };
}
