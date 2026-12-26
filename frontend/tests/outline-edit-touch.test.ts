import { EditorView } from "@codemirror/view";
import { afterEach, describe, expect, it, vi } from "vitest";

import { outlineServer } from "./outline-data";
import { sections, split } from "./outline-dom";
import { settle } from "./paper-dom";

afterEach(() => void vi.restoreAllMocks());

async function show(view: string, pointerType = "mouse"): Promise<void> {
  document.querySelector(`[data-outline-view="${view}"]`)!.dispatchEvent(new PointerEvent("click", { bubbles: true, pointerType }));
  await vi.dynamicImportSettled();
  await settle();
}

describe("the outline pane's Edit", () => {
  it.each([
    ["touch", "read", 3],
    ["mouse", "read", 1],
    ["touch", "sections", 1],
  ])("Edit, by %s from %s, opens at line %i with line 3 the first in view of Read", async (pointerType, from, line) => {
    outlineServer();
    await split();
    await vi.waitFor(() => expect(sections()).toHaveLength(2));
    await show("read");
    await vi.waitFor(() => expect(document.querySelector("[data-outline] [data-read-side] h2")).not.toBeNull());
    vi.spyOn(HTMLElement.prototype, "getBoundingClientRect").mockImplementation(function (this: HTMLElement) {
      return new DOMRect(0, { DIV: 100, H1: 40, H2: 110 }[this.tagName] ?? 0, 300, 20);
    });
    if (from === "sections") await show(from);
    await show("edit", pointerType);
    await vi.waitFor(() => expect(document.querySelector("[data-outline] .cm-editor")).not.toBeNull());
    await vi.waitFor(() => {
      const { state } = EditorView.findFromDOM(document.querySelector("[data-outline] .cm-editor") as HTMLElement)!;
      expect(state.doc.lineAt(state.selection.main.head).number).toBe(line);
    });
  });
});
