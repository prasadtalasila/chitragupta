import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, reactive } from "vue";

import * as client from "@/api/client";
import { acceptSources, unacceptSources } from "@/api/sources";
import { getUncitedCards, refileUncited, searchPassages } from "@/api/uncited";
import type { CardType } from "@/cards/types";
import type { UncitedRow } from "@/cards/uncited/context";
import { useUncitedType } from "@/cards/uncitedType";

import { hitOf, INTEROP, FACTORY, searchAnswer } from "./corpus-data";
import { mountWithApp } from "./helpers";
import { DRAFT } from "./sources-data";
import { button, buttons, chip, click, opened, section, tearDown, text, view } from "./sources-dom";
import { BARE, by, CARDS, OPENING, SYNCED, TRUST, uncited } from "./uncited-data";
import { alert, card, openCard, setUpUncited, shownIds, status, uncitedChips, writeText } from "./uncited-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/uncited", () => ({ getUncitedCards: vi.fn(), refileUncited: vi.fn(), searchPassages: vi.fn() }));

const HITS = [{ ...hitOf(INTEROP, "Digital-twin pilots rarely die of modelling problems; they die of integration."), page: 1 }, hitOf(FACTORY, "The twin began as a monitoring dashboard.")];
const ORDINARY = "Uncited prose is ordinary in a tutorial: no cards.";

describe("the Uncited card type", () => {
  beforeEach(setUpUncited);
  afterEach(tearDown);

  it("is named Uncited in both views, filters Bare first, and ranks bare above in-block above accepted", async () => {
    let type!: CardType<UncitedRow>;
    const editor = { track: vi.fn(), unsaved: () => false, saved: () => false, selectClaim: vi.fn() };
    const source = reactive({ draft: DRAFT, editor, revision: 0, saves: 0, reads: 1, enabled: true, expect: "e".repeat(64), eager: false });
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ cards: by(TRUST, { state: "accepted" }) }));
    await mountWithApp({ setup: () => ((type = useUncitedType(source)), () => h("div")) });
    await vi.waitFor(() => expect(type.rows()).toHaveLength(4));
    expect([type.name, type.views, type.multi, type.tracked]).toEqual(["Uncited", ["edit", "read"], true, true]);
    expect(type.filters.map((filter) => [filter.key, filter.label])).toEqual([
      ["bare", "Bare"],
      ["in-block", "Nearby"],
      ["accepted", "Done"],
    ]);
    expect(type.rows().map((row) => [row.id, row.worst, row.hide])).toEqual([
      [`${BARE}:16`, 2.4, BARE],
      [`${OPENING}:5`, 1.6, OPENING],
      [`${SYNCED}:22`, 1.6, SYNCED],
      [`${TRUST}:31`, 0, undefined],
    ]);
    expect(type.filters.map((filter) => type.rows().filter(filter.test).length)).toEqual([1, 2, 1]);
    expect(editor.track).toHaveBeenCalledWith("Uncited", CARDS.map((one) => ({ id: `${one.id}:${one.line}`, line: one.line, span: one.span })));
    expect(refileUncited).not.toHaveBeenCalled();
  });

  it("shows Bare alone by default, beside the other types, and adds Nearby and Done on request", async () => {
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ cards: by(TRUST, { state: "accepted" }) }));
    await opened();
    expect(getUncitedCards).toHaveBeenCalledWith(DRAFT);
    expect([...document.querySelectorAll("[data-type-chip]")].map((found) => text(found))).toEqual(["Rewrite", "Feedback", "Sources", "Style", "Coverage", "Uncited", "Verbatim", "Reader"]);
    await section("Uncited");
    expect(uncitedChips()).toEqual(["Bare 1", "Nearby 2", "Done 1"]);
    expect([...document.querySelectorAll("[data-cards-menu] [data-menu-section]")].map((found) => found.getAttribute("data-menu-section"))).toEqual(["Rewrite", "Feedback", "Sources", "Style", "Coverage", "Uncited", "Verbatim", "Reader"]);
    expect([...document.querySelectorAll("[data-cards-menu] [data-chip]")].map((found) => text(found))).toEqual(["All 0", "All 0", "Queries 0", "Notes 0", "Rewrites 0", "All 0", "Weak 0", "Absent 0", "Check 0", "Edited 0", "Done 0", "All 0", "Errors 0", "Warns 0", "Hints 0", "Done 0", "Open 0", "Done 0", "Bare 1", "Nearby 2", "Done 1", "Open 0", "Cited 0", "Done 0", "All 0", "Wording 0", "Errors 0", "Settled 0"]);
    expect([...document.querySelectorAll("[data-type-chip], [data-chip]")].every((found) => text(found).length <= 10)).toBe(true);
    expect(text(await section("Style"))).toContain("Edit view only");
    expect(text(await section("Uncited"))).toContain("Re-checks after each save");
    expect(buttons(await section("Uncited"))).toEqual(["Uncited", "Bare 1", "Nearby 2", "Done 1"]);
    expect(shownIds()).toEqual([BARE]);
    expect(status()).toBe("Uncited current");
    await chip("in-block", "Uncited");
    expect(new Set(shownIds())).toEqual(new Set([BARE, OPENING, SYNCED]));
    await chip("bare", "Uncited");
    expect(new Set(shownIds())).toEqual(new Set([OPENING, SYNCED]));
    await chip("accepted", "Uncited");
    expect(shownIds()).toHaveLength(3);
    const accepted = card(TRUST);
    expect(buttons(accepted).slice(1)).toEqual(["Unaccept", "Edit here"]);
    expect(text(accepted.querySelector("[data-row-toggle]"))).toBe("Trust is behavioural as much as technical.accepted");
  });

  it("opens a bare row to its sentence, its section and its three actions", async () => {
    await opened();
    const bare = await openCard(BARE);
    expect(text(bare.querySelector("[data-sentence]"))).toBe(`“${CARDS[0]!.sentence}”`);
    expect(text(bare.querySelector("[data-where]"))).toBe("§ 1. Introduction · no citation in this paragraph");
    expect(buttons(bare).slice(1)).toEqual(["Find a source", "Accept", "Edit here"]);
  });

  it("names a citing block and a sentence before the first heading", async () => {
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ cards: by(BARE, { section: null, block_cites: true }) }));
    await opened();
    expect(text((await openCard(BARE)).querySelector("[data-where]"))).toBe("Before the first heading · the paragraph cites elsewhere");
  });

  it("draws a row whose sentence was edited and not saved dashed, with only Edit here", async () => {
    await opened();
    const line = view().state.doc.line(16);
    const at = line.from + line.text.indexOf("three");
    view().dispatch({ changes: { from: at, to: at + 5, insert: "four" } });
    await vi.waitFor(() => expect(card(BARE).dataset.edited).toBe("true"));
    expect(card(BARE).className).toContain("border-dashed");
    await click(card(BARE).querySelector<HTMLElement>("[data-row-toggle]")!);
    expect(button(card(BARE), "Find a source").disabled).toBe(true);
    const edited = await openCard(BARE);
    expect(text(edited)).toContain("edited, re-checks after save · Find a source and Accept wait until then");
    expect(buttons(edited).slice(1)).toEqual(["Find a source", "Accept", "Edit here"]);
    expect([button(edited, "Find a source").disabled, button(edited, "Accept").disabled, button(edited, "Edit here").disabled]).toEqual([true, true, false]);
    await click(button(edited, "Edit here"));
    const { from: start, to } = view().state.selection.main;
    expect(view().state.sliceDoc(start, to)).toBe(`This survey groups the sample corpus into four themes -- keeping the\ntwin true to its asset, using its state stream, and integrating it with\neverything else -- and closes with the gaps the corpus leaves open.`);
  });

  it("selects the sentence on Edit here", async () => {
    await opened();
    await click(button(await openCard(BARE), "Edit here"));
    const { from, to } = view().state.selection.main;
    expect(view().state.sliceDoc(from, to).replace(/\s+/g, " ")).toBe(CARDS[0]!.sentence);
  });

  it("accepts the card's one id, says so with Undo, and Undo un-accepts it", async () => {
    await opened();
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ cards: by(BARE, { state: "accepted" }) }));
    await click(button(await openCard(BARE), "Accept"));
    expect(acceptSources).toHaveBeenCalledWith(DRAFT, [BARE]);
    expect(text(document.querySelector("[data-uncited-toast]"))).toBe("Accepted the uncited sentence at line 16 · Undo");
    expect(shownIds()).toEqual([]);
    await chip("accepted", "Uncited");
    expect(shownIds()).toEqual([BARE]);
    expect(buttons(await openCard(BARE)).slice(1)).toEqual(["Unaccept", "Edit here"]);
    vi.mocked(getUncitedCards).mockResolvedValue(uncited());
    await click(button(document.querySelector("[data-uncited-toast]")!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledWith(DRAFT, [BARE]);
    expect(document.querySelector("[data-uncited-toast]")).toBeNull();
    expect(card(BARE).dataset.state).toBe("bare");
  });

  it("lets the Accepted message go after a few seconds, and un-accepts from a row", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    await click(button(await openCard(BARE), "Accept"));
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ cards: by(BARE, { state: "accepted" }) }));
    await click(button(card(BARE), "Accept"));
    vi.advanceTimersByTime(5000);
    await vi.waitFor(() => expect(document.querySelector("[data-uncited-toast]")).toBeNull());
    await chip("accepted", "Uncited");
    await click(card(BARE).querySelector<HTMLElement>("[data-row-toggle]")!);
    await click(button(card(BARE), "Unaccept"));
    expect(unacceptSources).toHaveBeenCalledWith(DRAFT, [BARE]);
  });

  it("says the server is not answering when an accept gets no answer, and reads nothing again", async () => {
    vi.mocked(acceptSources).mockRejectedValueOnce(new client.Refusal("no answer"));
    vi.mocked(unacceptSources).mockRejectedValueOnce(new client.Refusal("no answer"));
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ cards: by(TRUST, { state: "accepted" }) }));
    await opened();
    await click(button(await openCard(BARE), "Accept"));
    expect(text(alert())).toBe("The server is not answering.");
    expect(document.querySelector("[data-uncited-toast]")).toBeNull();
    await chip("accepted", "Uncited");
    await click(button(await openCard(TRUST), "Unaccept"));
    expect(getUncitedCards).toHaveBeenCalledTimes(1);
  });

  it("says plainly that the sentence changed when the core refuses an accept, and reads the cards again", async () => {
    vi.mocked(acceptSources).mockRejectedValueOnce(new client.Refusal("usage", "", { reason: "usage", message: "NotAcceptable: unknown id 491fe09dcc87", exit_code: 2 }));
    await opened();
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ report: "stale" }));
    await click(button(await openCard(BARE), "Accept"));
    expect(text(alert())).toBe("This sentence changed since the last check; re-checking…");
    expect(text(document.querySelector("[data-cards-head]"))).not.toContain("NotAcceptable");
    expect(getUncitedCards).toHaveBeenCalledTimes(3);
    expect(refileUncited).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["record_unreadable", "The acceptance record is unreadable (bad JSON), so this run will not rewrite it."],
    ["writer_busy", "Another command is writing this draft's acceptance record."],
  ])("gives the core's own reason when it refuses an accept with %s, and does not say the sentence changed", async (reason, message) => {
    vi.mocked(acceptSources).mockRejectedValueOnce(new client.Refusal(reason, "", { reason: reason as never, message, exit_code: 2 }));
    await opened();
    await click(button(await openCard(BARE), "Accept"));
    expect(text(alert())).toBe(message);
    expect(getUncitedCards).toHaveBeenCalledTimes(1);
    expect(refileUncited).not.toHaveBeenCalled();
    expect(button(card(BARE), "Accept")).toBeDefined();
  });

  it("re-files after an accept that finds the filed report no longer current", async () => {
    await opened();
    vi.mocked(getUncitedCards).mockResolvedValueOnce(uncited({ report: "stale", cards: by(BARE, { state: "accepted" }) }));
    await click(button(await openCard(BARE), "Accept"));
    expect(refileUncited).toHaveBeenCalledTimes(1);
    vi.mocked(getUncitedCards).mockResolvedValueOnce(uncited({ report: "stale" }));
    await click(button(document.querySelector("[data-uncited-toast]")!, "Undo"));
    expect(refileUncited).toHaveBeenCalledTimes(2);
  });

  it("says when the browser will not copy, naming the citation to copy by hand", async () => {
    writeText.mockRejectedValueOnce(new Error("denied"));
    vi.mocked(searchPassages).mockImplementation(async (q) => searchAnswer(q, HITS));
    await opened();
    await click(button(await openCard(BARE), "Find a source"));
    const hit = card(BARE).querySelector<HTMLElement>("[data-hit]")!;
    await click(button(hit, "Copy citation"));
    expect(text(card(BARE).querySelector("[data-find-source] [role=alert]"))).toBe(`The browser would not copy to the clipboard: copy [@${INTEROP}] by hand.`);
    expect(buttons(hit)).toEqual(["Copy citation"]);
    await click(button(hit, "Copy citation"));
    expect(card(BARE).querySelector("[data-find-source] [role=alert]")).toBeNull();
  });

  it("finds a source by the sentence alone and copies a Markdown citation, writing nothing", async () => {
    vi.mocked(searchPassages).mockImplementation(async (q) => searchAnswer(q, HITS));
    await opened();
    const bare = await openCard(BARE);
    await click(button(bare, "Find a source"));
    expect(searchPassages).toHaveBeenCalledWith(CARDS[0]!.sentence);
    const hits = [...bare.querySelectorAll("[data-hit]")];
    expect(hits.map((found) => text(found.querySelector("[data-hit-key]")))).toEqual([`${INTEROP} · p. 1`, FACTORY]);
    expect(text(hits[0]!)).toContain("“Digital-twin pilots rarely die of modelling problems; they die of integration.”");
    expect(text(bare.querySelector("[data-find-source]"))).toContain(`Nothing is inserted. Copy citation copies [@${INTEROP}]; paste it where you want it.`);
    await click(button(hits[1] as HTMLElement, "Copy citation"));
    expect(writeText).toHaveBeenCalledWith(`[@${FACTORY}]`);
    expect(buttons(hits[1]!)).toEqual(["Copied"]);
    expect(acceptSources).not.toHaveBeenCalled();
  });

  it("copies a LaTeX citation for a LaTeX draft", async () => {
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ latex: true }));
    vi.mocked(searchPassages).mockImplementation(async (q) => searchAnswer(q, HITS));
    await opened();
    await click(button(await openCard(BARE), "Find a source"));
    await click(button(card(BARE).querySelector("[data-hit]")!, "Copy citation"));
    expect(writeText).toHaveBeenCalledWith(`\\citep{${INTEROP}}`);
  });

  it("starts the search from the collapsed row, and says when nothing matched or the search failed", async () => {
    let answered!: () => void;
    vi.mocked(searchPassages).mockImplementationOnce((q) => new Promise((done) => (answered = () => done(searchAnswer(q)))));
    await opened();
    await click(card(BARE).querySelector<HTMLElement>("[data-row-toggle]")!);
    await click(button(card(BARE), "Find a source"));
    expect(card(BARE).querySelector("[data-row-toggle]")!.getAttribute("aria-expanded")).toBe("true");
    expect(text(card(BARE).querySelector("[data-find-source]"))).toBe("Searching the corpus…");
    answered();
    await vi.waitFor(() => expect(text(card(BARE).querySelector("[data-no-passage]"))).toBe("No passage in the corpus matched this sentence."));
    vi.mocked(searchPassages).mockRejectedValueOnce(new client.Refusal("no answer"));
    await click(button(card(BARE), "Find a source"));
    expect(text(card(BARE).querySelector("[data-find-source] [role=alert]"))).toBe("The server is not answering.");
  });

  it("says a sentence too long to search is, and offers no search", async () => {
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ cards: by(BARE, { search: null }) }));
    await opened();
    await click(card(BARE).querySelector<HTMLElement>("[data-row-toggle]")!);
    expect(buttons(card(BARE)).slice(1)).toEqual([]);
    const bare = await openCard(BARE);
    expect(text(bare.querySelector("[data-too-long]"))).toBe("This sentence is too long to search");
    expect(buttons(bare).slice(1)).toEqual(["Accept", "Edit here"]);
  });

  it("says why a genre where uncited prose is ordinary has no cards, rather than none found", async () => {
    vi.mocked(getUncitedCards).mockResolvedValue(uncited({ genre: "tutorial", standing: "ordinary", note: ORDINARY, cards: [] }));
    await opened();
    expect(text(document.querySelector('[data-type-chip="Uncited"]'))).toBe("Uncited");
    expect(document.querySelector<HTMLElement>('[data-type-chip="Uncited"]')!.title).toBe("Uncited: none for this draft");
    expect(document.querySelector('[data-status-dot="Uncited"]')).toBeNull();
    expect(document.querySelector('[data-type-chip="Uncited"]')!.className).toContain("border-dashed");
    expect(text((await section("Uncited")).querySelector("[data-uncited-note]"))).toBe(ORDINARY);
  });
});
