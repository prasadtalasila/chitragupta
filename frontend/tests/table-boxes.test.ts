import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import HelpArticle from "@/shell/HelpArticle.vue";

import { at, begin, button, end, key, marked, pane, press, read, scene } from "./edit-here-dom";
import { mountWithApp, stubResizeObserver } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT } from "./steps-data";

const TABLE = "Before.\n\n| Paper | Claim |\n| --- | --- |\n| One | Yes |\n\nAfter.\n";
let wide: boolean;

beforeEach(() => {
  begin();
  wide = true;
  scene.texts[DRAFT] = TABLE;
  vi.spyOn(HTMLElement.prototype, "scrollWidth", "get").mockImplementation(function (this: HTMLElement) {
    return this.matches(".help-table") && wide ? 900 : 0;
  });
});
afterEach(end);

const box = () => document.querySelector<HTMLElement>(".help-table")!;
const said = () => ["tabindex", "role", "aria-label"].map((name) => box().getAttribute(name));

describe("a table's box in Read", () => {
  it("moves on from its block with the arrows, Home and End, and keeps Left and Right for its own scroll", async () => {
    await read();
    for (const [name, line] of [["ArrowDown", 7], ["ArrowUp", 1], ["End", 7], ["Home", 1]] as const) {
      box().focus();
      expect(key(box(), name).defaultPrevented).toBe(true);
      expect(document.activeElement).toBe(at(line));
    }
    box().focus();
    expect([key(box(), "ArrowRight").defaultPrevented, key(box(), "ArrowLeft").defaultPrevented]).toEqual([false, false]);
    expect(document.activeElement).toBe(box());
  });

  it("opens the editor at its table with Enter", async () => {
    const { mode } = await read();
    box().focus();
    key(box(), "Enter");
    expect(mode.value).toBe("edit");
  });

  it("goes on to Edit here with Tab, and back to the table's block", async () => {
    await read();
    await press(box().querySelector("td")!);
    const block = box().parentElement!;
    expect([marked().length, block.contains(marked()[0]!)]).toEqual([1, true]);
    box().focus();
    expect(key(box(), "Tab").defaultPrevented).toBe(true);
    expect(document.activeElement).toBe(button());
    key(button()!, "Tab", true);
    expect(document.activeElement).toBe(block);
  });

  it("is a named Tab stop only while its table is wider than it", async () => {
    await read();
    expect(said()).toEqual(["0", "region", "Table"]);
    wide = false;
    scene.resize(pane(), 900);
    expect(said()).toEqual([null, null, null]);
    wide = true;
    scene.resize(pane(), 300);
    box().focus();
    wide = false;
    scene.resize(pane(), 900);
    expect(said()).toEqual(["0", "region", "Table"]);
  });
});

describe("a table's box in Help", () => {
  it("is a named Tab stop only while its table is wider than it", async () => {
    const { resize } = stubResizeObserver();
    vi.stubGlobal("fetch", vi.fn(async () => new Response('<div class="help-table"><table></table></div>')));
    await mountWithApp(HelpArticle, { slug: "draft", at: "", title: "Draft", contents: false });
    await vi.waitFor(() => expect(box()).not.toBeNull());
    await settle();
    resize(document.querySelector("article")!, 300);
    expect(said()).toEqual(["0", "region", "Table"]);
    wide = false;
    resize(document.querySelector("article")!, 900);
    expect(said()).toEqual([null, null, null]);
  });
});
