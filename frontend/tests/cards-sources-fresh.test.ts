import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { acceptSources, getSources, recheckSources } from "@/api/sources";
import { bufferKey, buffers } from "@/editor/buffers";

import { FACTORY, SYNC } from "./corpus-data";
import { settle } from "./landing-dom";
import { by, DRAFT, sources, TEXT } from "./sources-data";
import { button, click, deferred, disk, open, opened, row, setUp, shown, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));

const OFTEN = "Factories often schedule maintenance with quantum annealers.";
const often = () => view().dispatch({ changes: { from: view().state.doc.toString().indexOf("schedule"), insert: "often " } });
const state = (citekey: string) => row(citekey).getAttribute("data-state");
const said = (citekey: string) => text(row(citekey));

describe("a Source card is never shown as current for text it was not checked against", () => {
  beforeEach(setUp);
  afterEach(tearDown);

  it("dashes an edited card with no page, re-checks after the save without holding it, then reloads", async () => {
    await opened();
    often();
    await settle();
    expect(state(FACTORY)).toBe("edited");
    expect(row(FACTORY).className).toContain("border-dashed");
    expect(text(row(SYNC).querySelector("[data-row-toggle]"))).toContain("p. 2");
    const edited = await open(FACTORY);
    expect(said(FACTORY)).toContain("edited, re-checks after save");
    expect(button(edited, "See source").disabled).toBe(true);
    const pending = deferred();
    vi.mocked(recheckSources).mockReturnValueOnce(pending.promise);
    await click(document.querySelector("[data-editor-save]")!);
    expect(document.body.textContent).toContain("Saved on disk");
    expect(recheckSources).toHaveBeenCalledWith(DRAFT);
    expect(said(FACTORY)).toContain("changed since the last check · re-checking…");
    vi.mocked(getSources).mockResolvedValue(sources({ cards: by(FACTORY, { claim: OFTEN }) }));
    pending.done();
    await settle();
    expect(state(FACTORY)).toBe("no support");
  });

  it("keeps an unsaved edit dashed when another card's Accept reads the cards again", async () => {
    await opened();
    often();
    await click(button(await open(SYNC), "Accept"));
    expect(acceptSources).toHaveBeenCalled();
    expect(getSources).toHaveBeenCalledTimes(2);
    expect(state(FACTORY)).toBe("edited");
  });

  it("keeps an edit typed while a re-check runs dashed, saying it re-checks after the save", async () => {
    await opened();
    const pending = deferred();
    vi.mocked(recheckSources).mockReturnValueOnce(pending.promise);
    await click(document.querySelector("[data-editor-save]")!);
    often();
    await open(FACTORY);
    expect(said(FACTORY)).toContain("edited, re-checks after save");
    pending.done();
    await settle();
    expect(state(FACTORY)).toBe("edited");
  });

  it("keeps an unsaved edit dashed when a change on disk reads the cards again", async () => {
    await opened();
    often();
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z", stale: true });
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(getSources).toHaveBeenCalledTimes(2);
    expect(state(FACTORY)).toBe("edited");
    expect(state(SYNC)).toBe("weak");
  });

  it("places cards by the saved lines when unsaved lines sit above them", async () => {
    await opened();
    view().dispatch({ changes: { from: 0, insert: "Intro.\n\nMore intro.\n\n" } });
    Object.assign(disk, { stale: true });
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(getSources).toHaveBeenCalledTimes(2);
    expect(shown()).toHaveLength(4);
    expect([state(FACTORY), state(SYNC)]).toEqual(["no support", "weak"]);
  });

  it("dashes every card in a buffer kept from before, until it is saved", async () => {
    buffers.set(bufferKey(DRAFT, undefined), { text: TEXT, expect: "e".repeat(64) });
    await opened();
    expect(new Set(shown().map((one) => state(one.split(" ")[0]!)))).toEqual(new Set(["edited"]));
    expect(said(SYNC)).not.toContain("p. 2");
    await click(document.querySelector("[data-editor-save]")!);
    await settle();
    expect(state(SYNC)).toBe("weak");
  });

  it("keeps a card dashed when the cards read again do not hold its words where the draft has them", async () => {
    vi.mocked(getSources).mockResolvedValue(sources({ cards: by(SYNC, { claim: "Twins never sleep." }) }));
    await opened();
    expect(state(SYNC)).toBe("edited");
  });
});
