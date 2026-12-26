import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { away, begin, chip, editing, end, fire, hover, keyButton, openPaper, opened, overlay, part, pass, press, preview, reading, reason, reread, tap } from "./cite-preview-dom";
import { cited, mouse } from "./cited-grid";
import { OVERVIEW, SYNC } from "./corpus-data";
import { unmountAll } from "./helpers";
import { CARDS, spanOf } from "./sources-data";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn(async () => ({ verb: "review agenda" })) }));

beforeEach(begin);
afterEach(end);

const scroller = () => document.querySelector<HTMLElement>("[data-scroller]")!;
const box = () => document.querySelector<HTMLTextAreaElement>("#elsewhere")!;

describe("closing the preview at a citekey", () => {
  it("closes on Esc, which neither the view nor the shell then acts on, and leaves the next Esc alone", async () => {
    const { workspace } = await reading();
    box().focus();
    await hover(OVERVIEW);
    expect(press("a").defaultPrevented).toBe(false);
    expect(preview()).not.toBeNull();
    workspace.mockClear();
    const stopped = vi.spyOn(KeyboardEvent.prototype, "stopPropagation");
    expect(press("Escape").defaultPrevented).toBe(true);
    await pass(0);
    expect(stopped).toHaveBeenCalled();
    expect([preview(), document.activeElement, workspace.mock.calls.length]).toEqual([null, box(), 0]);
    press("Escape");
    expect(workspace).toHaveBeenCalledTimes(1);
    expect(document.activeElement).not.toBe(box());
  });

  it("drops a waiting preview on Esc, which still reaches the view", async () => {
    const { workspace } = await reading();
    fire(chip(OVERVIEW), "pointerover");
    press("Escape", box());
    await pass(1000);
    expect(preview()).toBeNull();
    expect(workspace).toHaveBeenCalledTimes(1);
  });

  it("closes when the text scrolls, and follows a citekey the focus scrolled to", async () => {
    await reading();
    await hover(OVERVIEW);
    fire(scroller(), "scroll");
    await pass(0);
    expect(preview()).toBeNull();
    unmountAll();
    const { host } = await reading();
    host.point({ citekey: OVERVIEW, at: { line: 3, column: null }, rect: new DOMRect(10, 500, 30, 20), touch: false });
    scroller().scrollTop = 300;
    fire(scroller(), "scroll");
    await pass(350);
    expect(host.shown!.rect).toMatchObject({ x: 10, y: 200, width: 30, height: 20 });
  });

  it("closes when the view shows another text, and with its view", async () => {
    const { source } = await reading();
    await hover(OVERVIEW);
    source.expect = "a".repeat(64);
    await pass(0);
    expect(preview()).toBeNull();
    fire(chip(SYNC), "pointerover");
    unmountAll();
    await pass(1000);
    expect(preview()).toBeNull();
  });
});

describe("the preview and the focus", () => {
  it("never takes the focus, and describes the focused citekey", async () => {
    await reading();
    keyButton(OVERVIEW).focus();
    await pass(350);
    expect(document.activeElement).toBe(keyButton(OVERVIEW));
    const described = document.getElementById(keyButton(OVERVIEW).getAttribute("aria-describedby")!)!;
    expect(described.textContent).toContain("Digital twins mirror a physical asset in real time.");
    expect(described.querySelector("button")).toBeNull();
    expect(preview()!.getAttribute("aria-label")).toBe(`Evidence for ${OVERVIEW}`);
    expect(preview()!.hasAttribute("aria-modal")).toBe(false);
    expect(document.querySelector("[aria-hidden='true'][data-aria-hidden]")).toBeNull();
    expect(fire(openPaper()!, "mousedown").defaultPrevented).toBe(true);
    box().focus();
    await pass(200);
    expect(preview()).toBeNull();
    expect(keyButton(OVERVIEW).hasAttribute("aria-describedby")).toBe(false);
  });

  it("describes a citekey focused while the pointer already rests on it, and no other", async () => {
    await reading();
    await hover(OVERVIEW);
    expect(keyButton(OVERVIEW).hasAttribute("aria-describedby")).toBe(false);
    keyButton(OVERVIEW).focus();
    await pass(0);
    expect(document.getElementById(keyButton(OVERVIEW).getAttribute("aria-describedby")!)!.textContent).toContain("Digital twins mirror");
    keyButton(SYNC).focus();
    await pass(0);
    expect([OVERVIEW, SYNC].map((citekey) => keyButton(citekey).hasAttribute("aria-describedby"))).toEqual([false, false]);
  });

  it("describes a citekey no longer once it has lost the focus, though the pointer keeps it open", async () => {
    await reading();
    await hover(OVERVIEW);
    keyButton(OVERVIEW).focus();
    await pass(0);
    expect(keyButton(OVERVIEW).hasAttribute("aria-describedby")).toBe(true);
    keyButton(OVERVIEW).blur();
    await pass(0);
    expect(preview()).not.toBeNull();
    expect(keyButton(OVERVIEW).hasAttribute("aria-describedby")).toBe(false);
  });

  it("stays while the focus is in it, lets Tab out, and gives the citekey the focus back without opening again", async () => {
    await reading();
    keyButton(OVERVIEW).focus();
    await pass(350);
    openPaper()!.focus();
    await pass(1000);
    expect(preview()).not.toBeNull();
    expect(press("Tab").defaultPrevented).toBe(false);
    press("Escape");
    await pass(1000);
    expect([preview(), document.activeElement]).toEqual([null, keyButton(OVERVIEW)]);
  });

  it("opens at the pointer for a citekey that has kept the focus since its preview closed", async () => {
    await reading();
    keyButton(OVERVIEW).focus();
    await pass(350);
    press("Escape");
    await pass(1000);
    expect(preview()).toBeNull();
    await hover(OVERVIEW);
    expect(preview()).not.toBeNull();
    fire(chip(OVERVIEW), "pointerover");
    await pass(1000);
    expect(preview()).not.toBeNull();
  });

  it("closes once the focus has left it", async () => {
    await reading();
    await hover(OVERVIEW);
    away();
    openPaper()!.focus();
    await pass(1000);
    expect(preview()).not.toBeNull();
    box().focus();
    await pass(200);
    expect(preview()).toBeNull();
  });

  it("closes on Esc when nothing had the focus before it", async () => {
    const { host } = await reading();
    await hover(OVERVIEW);
    host.enter("focus");
    host.close();
    await pass(0);
    expect(preview()).toBeNull();
  });
});

describe("the preview on a touch screen", () => {
  it("stays after a tap on its text, and closes after a tap elsewhere", async () => {
    await reading();
    tap(chip(OVERVIEW));
    await pass(350);
    const text = preview()!.querySelector("[data-preview-says]")!;
    tap(text);
    await pass(1000);
    expect(preview()).not.toBeNull();
    tap(text);
    await pass(1000);
    expect(preview()).not.toBeNull();
    tap(document.querySelector("[data-read] h1")!);
    await pass(200);
    expect(preview()).toBeNull();
  });

  it("opened by touch has Open paper and no hint, in Read and in Edit", async () => {
    await reading();
    tap(chip(OVERVIEW));
    keyButton(OVERVIEW).focus();
    await pass(350);
    expect([part("facts"), part("hint")]).toEqual(["p. 2 · wording: supported", null]);
    expect(openPaper()!.textContent!.trim()).toBe("Open paper");
    unmountAll();
    const { edit } = await editing();
    fire(edit.view.dom, "pointerdown", { pointerType: "touch" });
    const [clientX, clientY] = edit.on(`@${OVERVIEW}`);
    edit.view.contentDOM.dispatchEvent(new MouseEvent("mousemove", { bubbles: true, clientX, clientY }));
    await pass(350);
    expect([part("facts"), part("hint")]).toEqual(["p. 2 · wording: supported", null]);
    expect(openPaper()).not.toBeNull();
  });

  it("opened by mouse or focus after a tap elsewhere keeps its hint", async () => {
    await reading();
    tap(document.querySelector("[data-read] h1")!);
    keyButton(OVERVIEW).focus();
    await pass(350);
    expect(part("hint")).toBe("Shift+click · Enter");
    keyButton(OVERVIEW).blur();
    await pass(200);
    tap(document.querySelector("[data-read] h1")!);
    await hover(SYNC);
    expect(part("hint")).toBe("Shift+click · Enter");
  });
});

describe("the preview at a citekey in Edit view", () => {
  const TWO = `Twins drift [@${SYNC}]. Twins lag [@${SYNC}].`;
  const [first, second] = ["first", "second"];
  const card = (key: string, sentence: string) => ({ ...CARDS[1]!, id: key, key, line: 1, claim: sentence, span: spanOf(sentence, TWO) });
  const both = [card(first!, `Twins drift [@${SYNC}].`), card(second!, `Twins lag [@${SYNC}].`)];
  const placed = cited(TWO, [`@${SYNC}`, SYNC, first!], [`@${SYNC}`, SYNC, second!]);

  it("shows the card's passage and its own hint, and typing closes it or stops it opening", async () => {
    const { edit } = await editing();
    mouse(edit.view, "mousemove", edit.on(`@${OVERVIEW}`));
    await pass(350);
    expect([part("facts"), part("hint")]).toEqual(["p. 2 · wording: supported", "Shift+click"]);
    edit.insert(0, "x");
    await pass(0);
    expect(preview()).toBeNull();
    mouse(edit.view, "mouseleave", [0, 0]);
    mouse(edit.view, "mousemove", edit.on(`@${SYNC}`));
    edit.insert(0, "y");
    await pass(1000);
    expect(preview()).toBeNull();
  });

  it("asks for a save before a citekey typed since then is checked, and opens its paper from the start", async () => {
    const { edit } = await editing();
    edit.insert(0, `New [@${SYNC}].\n\n`);
    mouse(edit.view, "mousemove", edit.on(`@${SYNC}`));
    await pass(350);
    expect([part("says"), part("facts")]).toEqual(["Not checked yet: save to check this citation.", null]);
    mouse(edit.view, "mousedown", edit.on(`@${SYNC}`), { shiftKey: true });
    await opened();
    expect(preview()).toBeNull();
    expect(reason()).toBe("Not checked yet: save to check this citation. Showing the paper from its start.");
  });

  it("shows no passage of the sentence whose words were cut from before its key", async () => {
    const { edit } = await editing(TWO, placed, { cards: both });
    const at = TWO.indexOf("@");
    edit.remove(at, TWO.lastIndexOf("@"));
    expect(edit.made.text()).toBe(`Twins drift [@${SYNC}].`);
    expect(edit.made.citedAt(...edit.on(`@${SYNC}`))!.card).toBe("second");
    mouse(edit.view, "mousemove", edit.on(`@${SYNC}`));
    await pass(350);
    expect([part("says"), part("facts")]).toEqual(["edited, re-checks after save", null]);
    expect(preview()!.textContent).not.toContain(CARDS[1]!.passage!.text);
    mouse(edit.view, "mousedown", edit.on(`@${SYNC}`), { shiftKey: true });
    await opened();
    expect(overlay()!.querySelector("[data-matched]")).toBeNull();
    expect(reason()).toBe("This sentence changed since the last check: no passage is matched to it. Showing the paper from its start.");
  });

  it("closes when newer cards no longer hold its card, and stays when they do", async () => {
    const { edit, context } = await editing();
    mouse(edit.view, "mousemove", edit.on(`@${OVERVIEW}`));
    await reread(context, {});
    await pass(350);
    await reread(context, {});
    expect(preview()).not.toBeNull();
    await reread(context, { cards: [] });
    expect(preview()).toBeNull();
  });
});
