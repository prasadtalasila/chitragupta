import { EditorView } from "@codemirror/view";
import { expect, vi } from "vitest";

import DraftEditor from "@/editor/DraftEditor.vue";

import { answer } from "./corpus-data";
import { mountWithApp } from "./helpers";
import { CONFIRMED, DRAFT, ENVELOPE, ROW, style, TEXT } from "./style-cards-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

function server() {
  vi.stubGlobal(
    "fetch",
    vi.fn((path: string) => {
      if (path.startsWith("/api/draft/text?")) return answer({ draft: DRAFT, text: TEXT, expect: "e".repeat(64) });
      if (path.startsWith("/api/draft/style?")) return answer(style());
      if (path === "/api/confirm") return answer(CONFIRMED);
      if (path === "/api/draft/style/restore") return answer({ payload: { ...ENVELOPE, verb: "draft style restore", draft: DRAFT, restored: { id: "p.0001", ...ROW } }, snapshot: null, gate: null });
      return new Promise(() => undefined);
    }),
  );
}

export async function opened() {
  server();
  await mountWithApp(DraftEditor, { draft: DRAFT });
  await vi.waitFor(() => expect(document.querySelectorAll("[data-style-card]").length).toBeGreaterThan(0));
}

export const card = (id: string) => document.querySelector(`[data-style-card="${id}"]`) as HTMLElement;
export const button = (within: ParentNode, name: string) => [...within.querySelectorAll<HTMLButtonElement>("button")].find((found) => found.textContent?.trim() === name);

export function view(): EditorView {
  return EditorView.findFromDOM(document.querySelector(".cm-editor") as HTMLElement)!;
}
