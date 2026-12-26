import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";

import { at, begin, button, editsAt, end, marked, pane, press, read, scene, TEXT } from "./edit-here-dom";
import { settle } from "./landing-dom";
import { DRAFT } from "./steps-data";

beforeEach(begin);
afterEach(end);

describe("Edit here's place in the text", () => {
  it("stands past the edge of a text narrower than its pane", async () => {
    await read();
    scene.boxes = { 10: { top: 250, height: 26, width: 400 } };
    await press(at(10));
    expect(button()!.style.left).toBe("424px");
    expect(button()!.className).not.toContain("right-");
  });

  it("keeps to its paragraph as the pane is resized or redrawn, and whole within the pane", async () => {
    await read();
    scene.boxes = { 10: { top: 250, height: 26 } };
    await press(at(10));
    scene.boxes = { 10: { top: 300, height: 52 } };
    scene.resize(pane(), 400);
    await settle();
    expect(button()!.style.top).toBe("200px");
    scene.boxes = { 10: { top: 320, height: 52 } };
    pane().append(document.createComment("a figure"));
    await settle();
    expect(button()!.style.top).toBe("220px");
    scene.boxes = { 10: { top: 490, height: 52 } };
    pane().dispatchEvent(new Event("load"));
    await settle();
    expect(button()!.style.top).toBe("352px");
    scene.boxes = { 10: { top: 20, height: 152 } };
    pane().dispatchEvent(new Event("scroll"));
    await settle();
    expect(button()!.style.top).toBe("0px");
  });

  it("goes when the text changes under it, or another draft opens, and stays on a redraw of the same text", async () => {
    const { draft, shown } = await read();
    await press(at(10));
    await shown.value!.reload();
    await settle();
    expect(marked()).toEqual([at(10)]);
    button()!.focus();
    scene.texts[DRAFT] = `New.\n\n${TEXT}`;
    await shown.value!.reload();
    await settle();
    expect([button(), ...marked()]).toEqual([null]);
    await press(at(12), { y: 100 });
    expect(button()).not.toBeNull();
    scene.texts["content/drafts/dt-overview/copy.md"] = scene.texts[DRAFT];
    draft.value = "content/drafts/dt-overview/copy.md";
    await settle();
    expect([button(), ...marked()]).toEqual([null]);
  });

  it("goes when its line is no longer drawn, and when let go as it is being placed", async () => {
    await read();
    await press(at(10));
    at(10).remove();
    await settle();
    expect(button()).toBeNull();
    at(8).click();
    await nextTick();
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
    await settle();
    expect([button(), ...marked()]).toEqual([null]);
    at(8).click();
    void Promise.resolve().then(() => pane().click());
    await settle();
    expect([button(), ...marked()]).toEqual([null]);
  });

  it.each([
    ["touch", 5],
    ["pen", 5],
    ["mouse", 1],
  ])("Edit in the toolbar, by %s, opens at line %i with line 5 the first in view", async (type, line) => {
    const { mode } = await read();
    scene.boxes = Object.fromEntries([1, 3, 5, 7, 10].map((found, index) => [found, { top: 20 + index * 40, height: 30 }]));
    await press(document.querySelector('[data-tool][data-mode="edit"]')!, { type });
    expect(mode.value).toBe("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-editor")).not.toBeNull());
    await settle();
    await editsAt(line);
  });

  it("Edit tapped before the text is read opens the editor where it stands", async () => {
    const fetcher = fetch;
    vi.stubGlobal("fetch", (path: string) => (path.startsWith("/api/draft/text?") ? new Promise(() => undefined) : fetcher(path)));
    const { mode } = await read({}, "read", 1200, false);
    await press(document.querySelector('[data-tool][data-mode="edit"]')!, { type: "touch" });
    expect(mode.value).toBe("edit");
  });
});
