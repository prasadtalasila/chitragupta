import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getSources } from "@/api/sources";

import { away, begin, chip, end, fire, hover, keyButton, openPaper, opened, overlay, part, pass, press, preview, reading, reason, reread, serve, withCard } from "./cite-preview-dom";
import { answer, FACTORY, INTEROP, ledgerAnswer, OVERVIEW, ROWS, SYNC } from "./corpus-data";
import { CARDS } from "./sources-data";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn(async () => ({ verb: "review agenda" })) }));

beforeEach(begin);
afterEach(end);

const card = (citekey: string) => CARDS.find((one) => one.citekey === citekey)!;
const without = (citekey: string) => async (path: string) => answer(ledgerAnswer(path, { rows: ROWS.filter((row) => row.citekey !== citekey) }));

describe("the preview at a citekey in Read view", () => {
  it("opens after 350 ms, and not when the pointer moves on before", async () => {
    const { host } = await reading();
    expect(host.active).toBe(true);
    fire(chip(OVERVIEW), "pointerover");
    await pass(349);
    expect(preview()).toBeNull();
    away();
    await pass(1000);
    expect(preview()).toBeNull();
    await hover(OVERVIEW);
    expect(preview()).not.toBeNull();
  });

  it("shows the title, page, band and passage, and asks the server nothing", async () => {
    const fetcher = serve();
    await reading();
    const asked = fetcher.mock.calls.length;
    await hover(OVERVIEW);
    expect(part("title")).toBe("Digital Twins: Definitions, Distinctions, and a Short Taxonomy");
    expect(part("facts")).toBe("p. 2 · wording: supported");
    expect(part("says")).toBe("Digital twins mirror a physical asset in real time.");
    expect(preview()!.querySelector("[data-preview-says]")!.className).toContain("line-clamp-3");
    expect(part("hint")).toBe("Shift+click · Enter");
    expect(openPaper()!.textContent!.trim()).toBe("Open paper");
    expect(fetcher.mock.calls.length).toBe(asked);
    expect(getSources).toHaveBeenCalledTimes(1);
  });

  it("stays while the pointer is on it, and closes 200 ms after leaving both", async () => {
    await reading();
    await hover(OVERVIEW);
    away();
    await pass(199);
    fire(preview()!, "pointerenter", { bubbles: false });
    await pass(1000);
    expect(preview()).not.toBeNull();
    fire(preview()!, "pointerleave", { bubbles: false });
    await pass(199);
    expect(preview()).not.toBeNull();
    await pass(1);
    expect(preview()).toBeNull();
  });

  it("stays when the pointer goes back to its citekey, and gives way to another one", async () => {
    await reading();
    vi.spyOn(chip(SYNC), "getBoundingClientRect").mockReturnValue(new DOMRect(40, 0, 10, 10));
    await hover(OVERVIEW);
    away();
    await pass(100);
    fire(chip(OVERVIEW), "pointerover");
    await pass(1000);
    expect(part("facts")).toBe("p. 2 · wording: supported");
    fire(chip(SYNC), "pointerover");
    await pass(200);
    expect(preview()).toBeNull();
    await pass(150);
    expect(part("facts")).toBe("p. 2 · wording: weak");
  });

  it.each([
    ["an unchecked card", withCard(OVERVIEW, { state: "unchecked", passage: null, band: null }), "Not checked yet.", null],
    ["no card", { sentences: [] }, "Not checked yet.", null],
    ["a card that is not in the rows", { cards: [] }, "Not checked yet.", null],
    ["an edited card", withCard(OVERVIEW, { state: "edited" }), "edited, re-checks after save", null],
    ["a whole page", withCard(OVERVIEW, { passage: { page: 3, text: null, digest: null, index: null, count: 9 } }), "p. 3: a whole page, not a passage that can be quoted.", "wording: supported"],
    ["no matching passage", withCard(OVERVIEW, { passage: null, band: "no support found", state: "no support" }), "No passage in this paper shares the sentence's key words.", "wording: no support found"],
    ["a passage the paper lost", withCard(OVERVIEW, { passage: { ...card(OVERVIEW).passage!, index: null } }), "The paper was re-parsed; this passage is no longer in it.", "wording: supported"],
  ])("says so for %s, and offers the paper", async (_case, fields, says, facts) => {
    await reading(fields);
    await hover(OVERVIEW);
    expect([part("says"), part("facts"), openPaper() !== null]).toEqual([says, facts, true]);
  });

  it("shows no passage while the shown text is older than the cards", async () => {
    await reading({ fingerprint: "a".repeat(64) });
    await hover(OVERVIEW);
    expect([part("says"), part("facts")]).toEqual(["the shown text is out of date · reloading…", null]);
  });

  it("does not say not checked of a citekey that newer cards placed elsewhere", async () => {
    await reading({ fingerprint: "a".repeat(64), sentences: [] });
    await hover(OVERVIEW);
    expect(part("says")).toBe("the shown text is out of date · reloading…");
    openPaper()!.click();
    await opened();
    expect(reason()).toBe("Not checked yet. Showing the paper from its start.");
  });

  it("takes up newer cards while it is open", async () => {
    const { context } = await reading({ sentences: [] });
    await hover(OVERVIEW);
    expect(part("says")).toBe("Not checked yet.");
    await reread(context, {});
    expect(part("facts")).toBe("p. 2 · wording: supported");
  });

  it.each([
    ["not a parsed paper in your corpus", {}, "Not a parsed paper in your corpus."],
    ["unreadable", withCard(OVERVIEW, { note: "no text was extracted" }), "The source cannot be read: no text was extracted."],
  ])("opens nothing for a paper that is %s, and says so at once", async (_case, fields, says) => {
    if (says === "Not a parsed paper in your corpus.") serve(without(OVERVIEW));
    await reading(fields);
    fire(chip(OVERVIEW), "click", { shiftKey: true });
    await pass(0);
    expect([part("says"), part("facts"), part("hint"), openPaper(), overlay()]).toEqual([says, null, null, null, null]);
  });

  it("takes a citekey as known until the ledger's keys are loaded", async () => {
    serve(() => new Promise(() => undefined));
    await reading();
    await hover(OVERVIEW);
    expect([part("title"), openPaper() !== null]).toEqual([OVERVIEW, true]);
  });

  it("answers before the cards are read, and before the view has its scroller", async () => {
    const { host, context, scroller } = await reading();
    context.payload = null;
    scroller.value = null;
    host.point({ citekey: OVERVIEW, at: { line: 3, column: null }, rect: new DOMRect(10, 20, 30, 20), touch: false });
    await pass(350);
    expect(part("says")).toBe("Not checked yet.");
    expect(host.shown!.rect.y).toBe(20);
  });

  it("is not active for a file that has no cards", async () => {
    const { host } = await reading({}, false);
    expect(host.active).toBe(false);
    await hover(OVERVIEW);
    expect(preview()).toBeNull();
  });
});

describe("opening the paper from a citekey", () => {
  it("closes the preview and opens See source on the card, with Accept and Rephrase when it is flagged", async () => {
    await reading();
    await hover(SYNC);
    fire(chip(SYNC), "click", { shiftKey: true });
    await pass(0);
    expect(preview()).toBeNull();
    const dialog = await opened();
    expect([...dialog.querySelectorAll("button")].map((found) => found.textContent!.trim())).toEqual(expect.arrayContaining(["Accept", "Rephrase"]));
  });

  it("opens the whole paper with the reason when there is no card, and closes", async () => {
    const { context } = await reading({ sentences: [] });
    await hover(OVERVIEW);
    openPaper()!.click();
    const dialog = await opened();
    expect(dialog.querySelector("h2")!.textContent).toContain(OVERVIEW);
    expect(reason()).toBe("Not checked yet. Showing the paper from its start.");
    press("Escape");
    await pass(0);
    expect(context.bare).toBeNull();
    expect(overlay()).toBeNull();
  });

  it.each([
    ["Enter on it", () => void press("Enter")],
    [
      "Open paper reached from the keyboard",
      () => {
        openPaper()!.focus();
        openPaper()!.click();
      },
    ],
  ])("gives a citekey the focus back after %s, with no preview until it is left and turned to again", async (_case, open) => {
    await reading({ sentences: [] });
    keyButton(FACTORY).focus();
    await pass(350);
    expect(document.activeElement).toBe(keyButton(FACTORY));
    open();
    await opened();
    press("Escape");
    await pass(1000);
    expect([overlay(), preview(), document.activeElement]).toEqual([null, null, keyButton(FACTORY)]);
    keyButton(FACTORY).blur();
    press("Tab");
    keyButton(FACTORY).focus();
    await pass(350);
    expect(preview()).not.toBeNull();
    keyButton(FACTORY).blur();
    await pass(200);
    await hover(FACTORY);
    expect(preview()).not.toBeNull();
  });

  it("closes the preview for an overlay opened from anywhere, and for one that waits", async () => {
    const { context } = await reading();
    await hover(OVERVIEW);
    context.seeSource(card(OVERVIEW));
    await pass(0);
    expect(preview()).toBeNull();
    context.seeing = null;
    await pass(0);
    away();
    await hover(OVERVIEW);
    expect(preview()).not.toBeNull();
    context.bare = { citekey: OVERVIEW, reason: "r", by: Symbol("other view") };
    await pass(0);
    expect(preview()).toBeNull();
  });

  it("shows no preview for a pointer that has not moved since the paper over it closed", async () => {
    await reading();
    const here = { screenX: 40, screenY: 40, shiftKey: true };
    fire(chip(OVERVIEW), "pointerover", here);
    fire(chip(OVERVIEW), "click", here);
    await pass(0);
    expect(overlay()).not.toBeNull();
    away();
    press("Escape");
    await pass(0);
    expect(overlay()).toBeNull();
    fire(chip(OVERVIEW), "pointerover", here);
    await pass(1000);
    expect(preview()).toBeNull();
    away();
    fire(chip(OVERVIEW), "pointerover", { screenX: 41, screenY: 40 });
    await pass(350);
    expect(preview()).not.toBeNull();
  });

  it("shows no preview over an overlay that is still loading", async () => {
    const { context } = await reading();
    context.bare = { citekey: OVERVIEW, reason: "r", by: context.view };
    await pass(0);
    await hover(INTEROP);
    expect(preview()).toBeNull();
    context.bare = null;
    context.seeSource(card(OVERVIEW));
    away();
    await pass(0);
    await hover(INTEROP);
    expect(preview()).toBeNull();
  });
});
