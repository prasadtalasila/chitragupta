import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, provide, reactive } from "vue";

import { useSearchKeys } from "@/composables/useSearchKeys";
import { CITE, type Pointed } from "@/document/cited";
import MarkdownRead from "@/document/MarkdownRead.vue";
import { type Tinted, tintOf } from "@/document/tint";
import { useMarksStore } from "@/stores/marks";

import { OVERVIEW } from "./corpus-data";
import { at, begin, button, end, key, marked, pane, press, read, scene } from "./edit-here-dom";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT } from "./steps-data";

const TEXT = `# Twins\n\nA twin holds $a + b$ and [@${OVERVIEW}].\n\n\`\`\`\ncode\n\`\`\`\n\n![A figure](figures/loop.png)\n\nLast words, [a link](#twins).\n`;
const RANGES: readonly [number, Tinted["kind"], string, string][] = [
  [3, "word", "twin", "Untouched since survey-writer wrote it"],
  [3, "word", "$a + b$", "Written by ben (declared)"],
  [5, "code", "", "Created by survey-writer"],
  [9, "figure", "", "Created by an agent (declared)"],
  [11, "word", "words link", "Written by ana"],
];
const tint = RANGES.map(([line, kind, text, title]): Tinted => ({ line, kind, text, title, author: "agents", hue: 0 }));

const named = () => document.querySelector<HTMLElement>("[data-tint-author]");
const word = (line = 3) => at(line).querySelector<HTMLElement>("mark.agent-tint")!;
const touch = (target: Element, y = 0, options = {}) => press(target, { type: "touch", y, ...options });

beforeEach(() => {
  begin();
  scene.texts[DRAFT] = TEXT;
  Object.assign(tintOf(DRAFT), { on: true, ranges: tint, shown: ["agents"] });
});
afterEach(() => {
  tintOf(DRAFT).on = false;
  end();
});

describe("a mouse click on tinted text", () => {
  it("names the author as a tap does, and a click beside it closes that", async () => {
    await read();
    await press(word(), { type: "mouse" });
    expect(named()!.textContent!.trim()).toBe(RANGES[0]![3]);
    expect(marked()).toEqual([at(3)]);
    await press(at(1), { type: "mouse", y: 200 });
    expect(named()).toBeNull();
  });
});

describe("a tap on tinted text", () => {
  it("on a tinted word, equation, code block or figure says what its tooltip says", async () => {
    await read();
    const found = [word(), at(3).querySelector(".katex")!, at(5), at(9)];
    for (const [index, target] of found.entries()) {
      await touch(target.querySelector("*") ?? target, index * 100);
      expect(named()!.textContent!.trim()).toBe(RANGES[index]![3]);
      expect(target.getAttribute("title")).toBe(RANGES[index]![3]);
      expect(named()!.getAttribute("aria-label")).toBe("Who wrote this");
      expect(document.querySelectorAll("[data-tint-author]")).toHaveLength(1);
    }
  });

  it("marks the paragraph too, and leaves the focus on it", async () => {
    await read();
    at(3).focus();
    await touch(word());
    expect(marked()).toEqual([at(3)]);
    expect(button()).not.toBeNull();
    expect(named()).not.toBeNull();
    expect(document.activeElement).toBe(at(3));
  });

  it.each([
    ["near below Edit here stands below both", 130, 173],
    ["far below Edit here stands below the word", 300, 324],
    ["cut by the pane's foot stands below the pane", 390, 404],
  ])("its author's name for a word %s", async (_where, top, below) => {
    vi.spyOn(document.documentElement, "clientWidth", "get").mockReturnValue(390);
    vi.spyOn(document.documentElement, "clientHeight", "get").mockReturnValue(844);
    const drawn = (element: Element, y: number, height: number) => void (element.getBoundingClientRect = () => new DOMRect(20, y, 60, height));
    await read();
    drawn(pane(), 100, 300);
    await touch(word());
    drawn(button()!, 125, 44);
    await touch(word(), 100);
    drawn(word(), top, 20);
    await vi.waitFor(() => expect(named()!.parentElement!.style.transform).toMatch(new RegExp(`, ${below}px\\)$`)));
  });

  it("a tap elsewhere, a scroll or Esc closes it", async () => {
    await read();
    await touch(word());
    await touch(named()!.querySelector("p")!, 100);
    expect(named()).not.toBeNull();
    await touch(at(1), 200);
    expect(named()).toBeNull();
    await touch(word(), 300);
    pane().dispatchEvent(new Event("scroll"));
    await settle();
    expect(named()).toBeNull();
    await touch(word(), 400);
    expect(key(at(3), "Escape").defaultPrevented).toBe(true);
    await settle();
    expect(named()).toBeNull();
    expect(marked()).toEqual([at(3)]);
    key(at(3), "Escape");
    await settle();
    expect(marked()).toEqual([]);
  });

  it("any other key closes it and still does its own work", async () => {
    const { mode } = await read();
    await touch(word());
    key(at(3), "Enter");
    await settle();
    expect([named(), mode.value]).toEqual([null, "edit"]);
  });

  it("closes as the tint goes off", async () => {
    await read();
    await touch(word());
    tintOf(DRAFT).on = false;
    await settle();
    expect(named()).toBeNull();
  });

  it("closes as the text is hidden, and not as it is resized", async () => {
    await read();
    await touch(word());
    scene.resize(pane(), 300);
    await settle();
    expect(named()).not.toBeNull();
    scene.resize(pane(), 0, 0);
    await settle();
    expect(named()).toBeNull();
  });

  it("a tap that ends a text selection or a scroll opens nothing", async () => {
    await read();
    await touch(word(), 0, { selects: at(11) });
    expect(named()).toBeNull();
    const pointer = (type: string) => word().dispatchEvent(new PointerEvent(type, { bubbles: true, pointerType: "touch" }));
    for (const ended of ["pointercancel", "pointerup"]) {
      pointer("pointerdown");
      pointer(ended);
      await settle();
      expect(named()).toBeNull();
    }
  });

  it("a tap on plain text or on a link opens nothing", async () => {
    await read();
    await touch(at(1), 100);
    expect(named()).toBeNull();
    await touch(at(11).querySelector("a mark")!, 200);
    expect(named()).toBeNull();
    await touch(word(11), 300);
    expect(named()!.textContent).toContain("Written by ana");
  });

  it("a tap on a citekey opens its preview instead, and only one of the two is ever open", async () => {
    stubResizeObserver();
    const point = vi.fn<(pointed: Pointed) => void>();
    const host = reactive({ active: true, shown: null as object | null, point, leave: () => undefined, open: () => undefined, close: () => void (host.shown = null) });
    await mountWithApp({
      setup() {
        provide(CITE, host);
        return () => h(MarkdownRead, { draft: DRAFT, text: TEXT, unknown: [], tint: [{ ...tint[2]!, line: 3 }], shown: ["agents"] });
      },
    });
    await settle();
    await touch(at(3));
    expect(named()).not.toBeNull();
    expect(point).not.toHaveBeenCalled();
    await touch(at(3).querySelector(".draft-cite button")!, 100);
    expect(named()).toBeNull();
    expect(point.mock.lastCall![0]).toMatchObject({ citekey: OVERVIEW, touch: true });
    host.shown = {};
    await touch(at(3), 200);
    expect([named() !== null, host.shown]).toEqual([true, null]);
    host.shown = {};
    await settle();
    expect(named()).toBeNull();
  });

  it("the page's own Esc lets it close before the words marked by a search", async () => {
    let keys!: ReturnType<typeof useSearchKeys>;
    await mountWithApp({ setup: () => ((keys = useSearchKeys()), () => h("div", { "data-tint-author": "" })) });
    const marks = useMarksStore();
    marks.show(["twin"]);
    keys.escape();
    expect(marks.active).toBe(true);
    named()!.remove();
    keys.escape();
    expect(marks.active).toBe(false);
  });
});
