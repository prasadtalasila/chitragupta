import { EditorView } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, provide, reactive, ref } from "vue";

import { CITE } from "@/document/cited";
import MarkdownRead from "@/document/MarkdownRead.vue";
import TexRead from "@/document/TexRead.vue";

import { withToken } from "./agent-server";
import { fire } from "./cite-preview-dom";
import { answer, ledgerAnswer, OVERVIEW, SYNC } from "./corpus-data";
import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";

const MD = `# Twins\n\nA twin [@${OVERVIEW}; @${SYNC}] and @${SYNC}.\n\nLast.`;
const TEX = `A twin \\citep{${OVERVIEW}, ${SYNC}}.\nBy \\citeauthor{${SYNC}} here.\n% \\cite{${SYNC}}`;
const FIRST = { citekey: OVERVIEW, at: { line: 3, column: 8 } };
const SECOND = { citekey: SYNC, at: { line: 3, column: 8 + OVERVIEW.length + 3 } };
const BOX = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => BOX as DOMRect;

beforeEach(withToken);
afterEach(() => {
  unmountAll();
  vi.restoreAllMocks();
});

async function read(view: "md" | "tex", active: boolean | null = true) {
  vi.stubGlobal("fetch", vi.fn((path: string) => answer(ledgerAnswer(path))));
  const calls: unknown[] = [];
  const host = reactive({
    active: active === true,
    shown: null,
    close: () => undefined,
    point: ({ citekey, at }: { citekey: string; at: object }) => void calls.push({ point: { citekey, at } }),
    leave: () => void calls.push("leave"),
    open: ({ citekey, at }: { citekey: string; at: object }) => void calls.push({ open: { citekey, at } }),
  });
  const edit = vi.fn();
  const text = ref(view === "md" ? MD : TEX);
  await mountWithApp({
    setup() {
      if (active !== null) provide(CITE, host);
      return () => (view === "md" ? h(MarkdownRead, { draft: "content/drafts/survey.md", text: text.value, unknown: [], onEdit: edit }) : h(TexRead, { text: text.value, unknown: [], onEdit: edit }));
    },
  });
  await settle();
  const root = document.querySelector<HTMLElement>("[data-read]")!;
  const chip = (index: number) => root.querySelectorAll<HTMLElement>(".draft-cite")[index]!;
  return { calls, host, edit, text, root, chip, key: (index: number) => chip(index).querySelector("button")! };
}

function press(target: Element, init: KeyboardEventInit): KeyboardEvent {
  const event = new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init });
  target.dispatchEvent(event);
  return event;
}

function everything(target: HTMLElement): void {
  fire(target, "pointerover");
  expect(fire(target, "mousedown", { shiftKey: true }).defaultPrevented).toBe(false);
  expect(fire(target, "click", { shiftKey: true }).defaultPrevented).toBe(false);
  fire(target, "pointerup", { pointerType: "touch" });
  target.focus();
  expect(press(target, { key: "Enter" }).defaultPrevented).toBe(false);
  target.blur();
}

describe.each(["md", "tex"] as const)("the %s view with no host", (view) => {
  it("keeps the title's tip, and answers nothing", async () => {
    const { calls, chip, edit, key, root } = await read(view, null);
    expect(chip(0).querySelector(".draft-cite-tip")?.textContent).toContain("Digital Twins");
    expect(root.querySelectorAll(".draft-cite")).toHaveLength(view === "md" ? 2 : 3);
    everything(key(0));
    expect(calls).toEqual([]);
    expect(edit).not.toHaveBeenCalled();
  });

  it("does the same while its host is not active, and drops the tip once it is", async () => {
    const { calls, chip, host, key, root } = await read(view, false);
    expect(root.querySelectorAll(".draft-cite")).toHaveLength(view === "md" ? 2 : 3);
    expect(chip(0).querySelector(".draft-cite-tip")?.textContent).toContain("Digital Twins");
    everything(key(0));
    expect(calls).toEqual([]);
    host.active = true;
    await settle();
    expect(chip(0).querySelector(".draft-cite-tip")).toBeNull();
    expect(key(0).textContent).toContain(", Digital Twins");
    expect(root.querySelectorAll(".draft-cite")).toHaveLength(3);
    if (view === "tex") expect(chip(2).querySelector(".draft-cite-tip")).not.toBeNull();
  });
});

describe("a citekey under a host", () => {
  it("is pointed at once while the pointer is on it, and left with it", async () => {
    const { calls, chip, key, root } = await read("md");
    fire(chip(0), "pointerover");
    fire(key(0), "pointerover");
    expect(calls).toEqual([{ point: FIRST }]);
    fire(key(1), "pointerover");
    fire(root.querySelector("p")!, "pointerover");
    fire(key(1), "pointerover");
    fire(root, "pointerleave");
    expect(calls.slice(1)).toEqual(["leave", { point: SECOND }, "leave", { point: SECOND }, "leave"]);
  });

  it("is left when its host stops being active", async () => {
    const { calls, host, key } = await read("md");
    fire(key(0), "pointerover");
    host.active = false;
    await settle();
    fire(key(0), "pointerover");
    expect(calls).toEqual([{ point: FIRST }, "leave"]);
  });

  it("is pointed at by focus, which an idle pointer elsewhere does not take away", async () => {
    const { calls, key, root } = await read("md");
    key(0).focus();
    fire(root.querySelector("h1")!, "pointerover");
    expect(calls).toEqual([{ point: FIRST }]);
    key(1).focus();
    key(1).blur();
    expect(calls.slice(1)).toEqual(["leave", { point: SECOND }, "leave"]);
  });

  it("is left when a redraw moves its focus to the block", async () => {
    const { calls, key, root, text } = await read("md");
    key(0).focus();
    text.value = MD.replace("A twin", "One twin");
    await settle();
    expect(document.activeElement).toBe(root.querySelector("p"));
    expect(calls).toEqual([{ point: FIRST }, "leave"]);
  });

  it("is pointed at by a tap until the next tap elsewhere, and not by a finger passing", async () => {
    const { calls, key, root } = await read("md");
    const touch = { pointerType: "touch" };
    fire(key(0), "pointerover", touch);
    expect(calls).toEqual([]);
    fire(key(0), "pointerup", touch);
    fire(root, "pointerleave", touch);
    key(0).focus();
    fire(key(1), "pointerup", { pointerType: "mouse" });
    expect(calls).toEqual([{ point: FIRST }]);
    fire(key(1), "pointerup", touch);
    key(0).blur();
    fire(root.querySelector("h1")!, "pointerup", touch);
    expect(calls.slice(1)).toEqual(["leave", { point: SECOND }, "leave"]);
  });

  it("opens on Shift+click, with nothing selected and no link followed, and on no other click", async () => {
    const { calls, key, root } = await read("md");
    const above = vi.fn();
    root.parentElement!.addEventListener("click", above);
    for (const init of [{ detail: 1 }, { detail: 2 }, { detail: 1, ctrlKey: true }, { detail: 1, shiftKey: true, button: 1 }, { ctrlKey: true }, { metaKey: true }, { altKey: true }]) {
      expect(fire(key(0), "mousedown", init).defaultPrevented).toBe(false);
      expect(fire(key(0), "click", init).defaultPrevented).toBe(false);
    }
    expect(fire(root.querySelector("h1")!, "click", { shiftKey: true }).defaultPrevented).toBe(false);
    expect(fire(key(0), "contextmenu").defaultPrevented).toBe(false);
    expect(calls).toEqual([]);
    expect(above).toHaveBeenCalledTimes(8);
    expect(fire(key(0), "mousedown", { shiftKey: true }).defaultPrevented).toBe(true);
    expect(fire(key(0), "click", { shiftKey: true }).defaultPrevented).toBe(true);
    expect(above).toHaveBeenCalledTimes(8);
    expect(calls).toEqual([{ open: FIRST }]);
  });

  it("is let go by the pointer that clicked it, though the click left it focused", async () => {
    const { calls, key, root } = await read("md");
    fire(key(0), "pointerover");
    key(0).focus();
    fire(root, "pointerleave");
    expect(calls).toEqual([{ point: FIRST }, "leave"]);
  });

  it("opens on Enter without editing the block, whose own Enter still edits, and chooses nothing on a click", async () => {
    const { calls, edit, key, root } = await read("md");
    expect(press(key(0), { key: "Enter" }).defaultPrevented).toBe(true);
    expect(press(key(0), { key: "Enter", repeat: true }).defaultPrevented).toBe(true);
    expect(calls).toEqual([{ open: FIRST }]);
    for (const init of [{ key: "a" }, { key: "Enter", ctrlKey: true }, { key: "Enter", metaKey: true }, { key: "Enter", altKey: true }]) press(key(0), init);
    expect(edit).not.toHaveBeenCalled();
    press(root.querySelector("p")!, { key: "Enter" });
    expect(edit).toHaveBeenLastCalledWith(3);
    fire(key(0), "dblclick");
    expect(edit).toHaveBeenCalledTimes(1);
    expect(calls).toHaveLength(1);
  });

  it("is a chip in Markdown when written bare", async () => {
    const { calls, chip } = await read("md");
    fire(chip(2), "pointerover");
    expect(calls).toEqual([{ point: { citekey: SYNC, at: { line: 3, column: MD.split("\n")[2]!.lastIndexOf("@") } } }]);
  });
});

describe("a citekey in the TeX view under a host", () => {
  const first = { citekey: OVERVIEW, at: { line: 1, column: 14 } };
  const text = { citekey: SYNC, at: { line: 2, column: 15 } };
  const from = TEX.indexOf("\\citeauthor{") + "\\citeauthor{".length;

  // The key drawn as text, ten to a character, wrapped after its fifth: the second row starts at 0.
  function drawn(at: number | null): void {
    vi.spyOn(EditorView.prototype, "posAtCoords").mockReturnValue(at);
    vi.spyOn(EditorView.prototype, "coordsForChar").mockImplementation((pos) => {
      const index = pos - from;
      if (index === 7) return null;
      const [left, top] = index < 5 ? [100 + index * 10, 0] : [(index - 5) * 10, 20];
      return { left, right: left + 10, top, bottom: top + 15 };
    });
  }

  it("works as a chip does, and one in a comment does nothing", async () => {
    const { calls, edit, key, root } = await read("tex");
    fire(key(0), "pointerover");
    fire(key(0), "click", { shiftKey: true });
    fire(root, "pointerleave");
    press(key(0), { key: "Enter" });
    expect(calls).toEqual([{ point: first }, { open: first }, "leave", { open: first }]);
    everything(key(2));
    expect(calls).toHaveLength(4);
    expect(edit).not.toHaveBeenCalled();
  });

  it("drawn as text is pointed at, tapped and opened on its own characters", async () => {
    const { calls, host, root } = await read("tex");
    const rects: DOMRect[] = [];
    const point = host.point;
    host.point = (pointed) => {
      rects.push((pointed as unknown as { rect: DOMRect }).rect);
      point(pointed);
    };
    const content = root.querySelector<HTMLElement>(".cm-content")!;
    drawn(from + 1);
    fire(content, "pointermove", { clientX: 112, clientY: 5 });
    fire(content, "pointermove", { clientX: 125, clientY: 5 });
    expect(calls).toEqual([{ point: text }]);
    expect([rects[0]!.left, rects[0]!.top, rects[0]!.width, rects[0]!.height]).toEqual([100, 0, 50, 15]);
    fire(content, "pointermove", { clientX: 300, clientY: 5 });
    expect(calls.slice(1)).toEqual(["leave"]);
    const tap = { pointerType: "touch", clientX: 5, clientY: 25 };
    fire(content, "pointerup", tap);
    content.focus();
    expect(calls.slice(2)).toEqual([{ point: text }]);
    expect(rects[1]!.top).toBe(20);
    expect(fire(content, "mousedown", { shiftKey: true, clientX: 112, clientY: 5 }).defaultPrevented).toBe(true);
    fire(content, "click", { shiftKey: true, clientX: 112, clientY: 5 });
    expect(calls.slice(3)).toEqual([{ open: text }]);
  });

  it.each(["pointerup", "focusin"])("drawn as text and tapped is let go by a %s elsewhere on the page", async (type) => {
    const { calls, root } = await read("tex");
    const elsewhere = document.body.appendChild(document.createElement("button"));
    drawn(from + 1);
    for (const each of ["pointerup", "focusin"]) fire(root.querySelector(".cm-content")!, each, { pointerType: "touch", clientX: 112, clientY: 5 });
    expect(calls).toEqual([{ point: text }]);
    fire(elsewhere, type, { pointerType: "touch" });
    expect(calls.slice(1)).toEqual(["leave"]);
  });

  it.each([
    ["outside the text", null, 112, 5],
    ["on other text", 0, 112, 5],
    ["left of the key", from, 90, 5],
    ["above it", from, 112, -5],
    ["below it", from + 1, 112, 17],
  ])("is not pointed at from %s", async (_, at, clientX, clientY) => {
    const { calls, root } = await read("tex");
    drawn(at);
    fire(root.querySelector(".cm-content")!, "pointermove", { clientX, clientY });
    expect(calls).toEqual([]);
  });
});
