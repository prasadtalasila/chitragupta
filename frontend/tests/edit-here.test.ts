import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { at, begin, button, CHAPTER, editsAt, end, key, marked, pane, press, read, scene } from "./edit-here-dom";
import { unmountAll } from "./helpers";
import { settle } from "./landing-dom";

beforeEach(begin);
afterEach(end);

describe("Edit here", () => {
  it.each(["mouse", "touch"])("a click on a paragraph marks it and shows Edit here at its right edge, by %s", async (type) => {
    await read();
    scene.boxes = { 10: { top: 250, height: 26 } };
    await press(at(10), { type });
    expect(marked()).toEqual([at(10)]);
    expect(button()!.textContent).toBe("Edit here");
    expect(button()!.style.top).toBe("150px");
    expect(button()!.className).toContain("right-3");
    expect(pane().contains(button())).toBe(false);
  });

  it("Edit here opens the editor at that line", async () => {
    const { mode } = await read();
    await press(at(8));
    await press(button()!, { x: 200 });
    expect(mode.value).toBe("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-editor")).not.toBeNull());
    await editsAt(8);
    mode.value = "read";
    await settle();
    expect([button(), ...marked()]).toEqual([null]);
    await press(at(10));
    await press(button()!, { x: 200 });
    await editsAt(10);
  });

  it("marks one paragraph at a time, and a click elsewhere, scrolling it out of view or Esc clears it", async () => {
    await read();
    await press(at(10));
    await press(at(8), { y: 100 });
    expect(marked()).toEqual([at(8)]);
    await press(pane(), { y: 200 });
    expect([button(), ...marked()]).toEqual([null]);
    for (const top of [20, 520]) {
      scene.boxes = { 10: { top: 250, height: 26 } };
      await press(at(10), { y: top });
      expect(button()).not.toBeNull();
      scene.boxes = { 10: { top, height: 26 } };
      pane().dispatchEvent(new Event("scroll"));
      await settle();
      expect([button(), ...marked()]).toEqual([null]);
    }
    scene.boxes = {};
    await press(at(10), { y: 300 });
    key(document.body, "a");
    await settle();
    expect(button()).not.toBeNull();
    button()!.focus();
    key(button()!, "Escape");
    await settle();
    expect([button(), ...marked()]).toEqual([null]);
    expect(document.activeElement).toBe(at(10));
    key(document.body, "Escape");
  });

  it("leaves the mark to the next Esc when this one closes something else", async () => {
    await read();
    const menu = document.body.appendChild(document.createElement("div"));
    await press(at(10));
    key(menu, "Escape");
    await settle();
    expect(marked()).toEqual([at(10)]);
    const taken = (event: Event) => event.preventDefault();
    window.addEventListener("keydown", taken, { capture: true });
    key(document.body, "Escape");
    window.removeEventListener("keydown", taken, { capture: true });
    await settle();
    expect(marked()).toEqual([at(10)]);
    menu.remove();
    key(document.body, "Escape");
    await settle();
    expect([button(), ...marked()]).toEqual([null]);
    for (const [index, from] of [at(8), pane().closest("[data-read-side]")!].entries()) {
      await press(at(8), { y: 100 + index * 100 });
      expect(marked()).toEqual([at(8)]);
      key(from, "Escape");
      await settle();
      expect(marked()).toEqual([]);
    }
  });

  it("a click that ends a text selection, or lands on a citekey, a link or a fold, marks nothing", async () => {
    await read();
    await press(at(10), { selects: at(10) });
    expect(button()).toBeNull();
    await press(at(10), { y: 100 });
    expect(marked()).toEqual([at(10)]);
    await press(at(8), { y: 200, selects: document.querySelector("[data-mode=edit]")! });
    expect(marked()).toEqual([at(8)]);
    document.getSelection()!.removeAllRanges();
    for (const [index, target] of [at(3).querySelector(".draft-cite-key")!, at(3).querySelector("a")!].entries()) {
      await press(target, { y: 300 + index * 100 });
      expect([button(), ...marked()]).toEqual([null]);
    }
    unmountAll();
    await read({ name: "outline.md" });
    const fold = document.createElement("button");
    fold.dataset.fold = "section";
    at(1).append(fold);
    await press(fold);
    expect(button()).toBeNull();
  });

  it("on a heading it sits beside ⋯ and covers neither", async () => {
    await read();
    await press(at(5));
    expect(button()!.className).toContain("right-15");
    expect(button()!.closest("[data-read-text]")).toBe(pane().parentElement);
  });

  it("Enter on a focused paragraph still opens Edit there", async () => {
    const { mode } = await read();
    await press(at(3));
    key(at(10), "Enter");
    await settle();
    expect(mode.value).toBe("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-editor")).not.toBeNull());
    await editsAt(10);
  });

  it("Tab goes from the marked paragraph to Edit here", async () => {
    await read();
    expect(key(at(10), "Tab").defaultPrevented).toBe(false);
    await press(at(10));
    at(10).focus();
    expect(key(at(10), "Tab", true).defaultPrevented).toBe(false);
    expect(key(at(3), "Tab").defaultPrevented).toBe(false);
    expect(key(at(10), "Tab").defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(button());
    expect(key(button()!, "Tab").defaultPrevented).toBe(false);
    expect(key(button()!, "Tab", true).defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(at(10));
  });

  it("is not drawn in a read-only file, nor side by side where the editor is already shown", async () => {
    const file = await read({ name: "scope.md", readOnly: true });
    await press(at(3));
    expect([button(), ...marked()]).toEqual([null]);
    key(at(3), "Enter");
    await settle();
    expect(file.mode.value).toBe("read");
    unmountAll();
    const { mode } = await read({}, "split");
    await press(at(3));
    expect([button(), ...marked()]).toEqual([null]);
    expect(mode.value).toBe("split");
  });

  it("works in a LaTeX draft", async () => {
    const { mode } = await read({ draft: CHAPTER });
    scene.boxes = { "An end.": { top: 260, height: 20, width: 300 } };
    const line = [...pane().querySelectorAll(".cm-line")].at(-1)!;
    await press(line);
    expect(marked().map((found) => found.textContent)).toEqual(["An end."]);
    expect(button()!.style.top).toBe("160px");
    pane().querySelector<HTMLElement>(".cm-content")!.focus();
    expect(key(document.activeElement!, "Tab").defaultPrevented).toBe(true);
    await press(button()!, { x: 200 });
    expect(mode.value).toBe("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-editor")).not.toBeNull());
    await editsAt(4);
  });

  it("a double-click does nothing more than a click", async () => {
    const { mode } = await read();
    await press(at(10));
    await press(at(10), { detail: 2, selects: at(10) });
    at(10).dispatchEvent(new MouseEvent("dblclick", { bubbles: true }));
    await settle();
    expect(marked()).toEqual([at(10)]);
    await press(button()!, { detail: 2 });
    expect(mode.value).toBe("read");
    button()!.click();
    await settle();
    expect(mode.value).toBe("edit");
  });
});
