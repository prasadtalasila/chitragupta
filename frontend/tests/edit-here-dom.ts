import { EditorView } from "@codemirror/view";
import { expect, vi } from "vitest";
import { h, ref } from "vue";

import { useLayoutStore } from "@/stores/layout";
import DraftDocument from "@/workspace/DraftDocument.vue";
import DraftToolbar from "@/workspace/DraftToolbar.vue";
import type { Mode } from "@/workspace/modes";

import { withToken } from "./agent-server";
import { answer, ledgerAnswer, OVERVIEW } from "./corpus-data";
import { mountWithApp, stubResizeObserver, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT } from "./steps-data";

export const CHAPTER = "content/drafts/dt-overview/trust-chapter.tex";
export const TEXT = `# Twins\n\nOne [@${OVERVIEW}] and [a link](#two).\n\n## Two\n\n- first\n- second\n\nLast.\n`;
const TEX = "\\section{Trust}\nA twin.\n\nAn end.";
const PANE = { left: 0, top: 100, width: 600, height: 400 };
const HTML_RECT = Element.prototype.getBoundingClientRect;

type Boxes = Record<string, { top?: number; height?: number; width?: number }>;
// The text of each draft as the server has it, and where the pane draws a block, by its line or its LaTeX text.
export const scene = { texts: {} as Record<string, string>, boxes: {} as Boxes, resize: null as unknown as ReturnType<typeof stubResizeObserver>["resize"] };

function rect({ left = 0, top = 0, width = 0, height = 0 }): DOMRect {
  return { left, top, width, height, right: left + width, bottom: top + height, x: left, y: top, toJSON: () => ({}) };
}

export function begin(): void {
  withToken();
  scene.resize = stubResizeObserver().resize;
  scene.texts = { [DRAFT]: TEXT, [CHAPTER]: TEX };
  scene.boxes = {};
  vi.stubGlobal("fetch", vi.fn((path: string) => {
    if (path.startsWith("/api/corpus/")) return answer(ledgerAnswer(path));
    const asked = new URL(path, "http://x").searchParams.get("draft")!;
    if (path.startsWith("/api/draft/text?")) return answer({ draft: asked, text: scene.texts[asked], expect: "e".repeat(64) });
    if (path.startsWith("/api/draft/dossier/file?")) return answer({ draft: asked, name: "scope.md", text: "# Scope\n\nMine.\n", expect: "e".repeat(64), editable: true });
    return new Promise(() => undefined);
  }));
  Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
  Range.prototype.getBoundingClientRect = () => rect({});
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
    if (this.matches("[data-read]:not([data-tex-read]), [data-tex-read] .cm-scroller")) return rect(PANE);
    if (!this.matches("[data-read] :is([data-line], .cm-line)")) return HTML_RECT.call(this);
    return rect({ left: 16, top: 250, width: 568, height: 26, ...scene.boxes[this.dataset.line ?? this.textContent!] });
  });
}

export function end(): void {
  document.getSelection()?.removeAllRanges();
  unmountAll();
  vi.restoreAllMocks();
}

export async function read(props: Record<string, unknown> = {}, start: Mode = "read", width = 1200, drawn = true) {
  const mode = ref<Mode>(start);
  const draft = ref((props.draft as string) ?? DRAFT);
  const shown = ref<InstanceType<typeof DraftDocument> | null>(null);
  await mountWithApp({
    setup: () => () =>
      h(DraftDocument, { ...props, draft: draft.value, mode: mode.value, onMode: (next: Mode) => (mode.value = next), ref: shown }, {
        toolbar: (slot: { fits: boolean; expect: string; editInView: (event: MouseEvent) => void }) => h(DraftToolbar, { ...slot, draft: draft.value, mode: mode.value, entry: null, onMode: (next: Mode) => (mode.value = next) }),
      }),
  });
  const layout = useLayoutStore();
  layout.setScreen("draft");
  layout.setWidth(1440);
  scene.resize(document.querySelector("[data-document]")!.parentElement!, width);
  if (drawn) await vi.waitFor(() => expect(document.querySelector("[data-read] [data-line], [data-tex-read] .cm-line")).not.toBeNull());
  await settle();
  return { mode, draft, shown };
}

export const at = (line: number) => [...document.querySelectorAll<HTMLElement>(`[data-read] [data-line="${line}"]`)].at(-1)!;
export const pane = () => document.querySelector<HTMLElement>("[data-read]")!;
export const button = () => document.querySelector<HTMLButtonElement>("[data-edit-chosen]");
export const marked = () => [...document.querySelectorAll<HTMLElement>("[data-chosen]")];

// The events of one press; a finger's come with no mouse of its own.
export async function press(target: Element, { type = "mouse", x = 0, y = 0, detail = 1, selects = null as Element | null } = {}): Promise<void> {
  const init = { bubbles: true, cancelable: true, clientX: x, clientY: y };
  target.dispatchEvent(new PointerEvent("pointerdown", { ...init, pointerType: type }));
  if (selects) select(selects);
  target.dispatchEvent(new PointerEvent("pointerup", { ...init, pointerType: type }));
  target.dispatchEvent(new MouseEvent("mousedown", { ...init, detail }));
  target.dispatchEvent(new PointerEvent("click", { ...init, detail, pointerType: type }));
  await settle();
}

export function key(target: EventTarget, name: string, shiftKey = false): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { key: name, shiftKey, bubbles: true, cancelable: true });
  target.dispatchEvent(event);
  return event;
}

export async function editsAt(line: number): Promise<void> {
  await vi.waitFor(() => {
    const view = EditorView.findFromDOM(document.querySelector("[data-edit-side] .cm-editor") as HTMLElement)!;
    expect(view.state.doc.lineAt(view.state.selection.main.head).number).toBe(line);
  });
}

export function select(element: Element): void {
  const range = document.createRange();
  range.selectNodeContents(element);
  document.getSelection()!.removeAllRanges();
  document.getSelection()!.addRange(range);
}
