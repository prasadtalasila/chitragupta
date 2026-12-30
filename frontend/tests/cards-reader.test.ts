import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, reactive } from "vue";

import { listCards } from "@/api/profile";
import { getReading } from "@/api/reader";
import type { ReaderRow } from "@/cards/reader/context";
import { useReaderType } from "@/cards/readerType";
import type { CardType } from "@/cards/types";
import { useAgentStore } from "@/stores/agent";

import { mountWithApp } from "./helpers";
import { settle } from "./landing-dom";
import { CARD_ROWS, DISMISSED, FINDINGS, hoursAgo, KNOWN, LINE, LOOSE, part, readAs, reading, state, TERM, WRONG } from "./reader-data";
import { alert, card, change, chips, dot, NONE_YET, openCard, prompt, refused, report, setUpReader, shownIds } from "./reader-dom";
import { DRAFT, OPENED } from "./sources-data";
import { button, buttons, chip, click, opened, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), getTaught: vi.fn(), markKnown: vi.fn(), forgetKnown: vi.fn(), fileAgenda: vi.fn() }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));

const says = (found: Partial<ReturnType<typeof reading>>) => vi.mocked(getReading).mockResolvedValue(reading(found));

async function typeOf(expected = OPENED, loaded = true) {
  let type!: CardType<ReaderRow>;
  const track = vi.fn();
  const editor = loaded ? { track, unsaved: () => false, saved: () => false, selectClaim: vi.fn() } : null;
  const source = reactive({ draft: DRAFT, editor, revision: 0, saves: 0, reads: 1, enabled: true, expect: expected });
  await mountWithApp({ setup: () => ((type = useReaderType(source)), () => h("div")) });
  await settle();
  return { type, track };
}

describe("the Reader card type", () => {
  beforeEach(setUpReader);
  afterEach(tearDown);

  it("is named Reader in both views, filters the open ones first, and ranks a correction above a wording above a settled one", async () => {
    says({ settled: { bbbb: DISMISSED } });
    const { type, track } = await typeOf();
    expect([type.name, type.views, type.tracked]).toEqual(["Reader", ["edit", "read"], true]);
    expect(type.filters.map((filter) => filter.key)).toEqual(["all", "wording", "correction", "settled"]);
    expect(type.rows().map((row) => [row.id, row.worst, row.hide])).toEqual([["mine:aaaa", 2.2, "aaaa"], ["mine:bbbb", 0, undefined], ["mine:cccc", 2.65, "cccc"]]);
    expect(type.filters.map((filter) => type.rows().filter(filter.test).map((row) => row.finding.id))).toEqual([["aaaa", "cccc"], ["aaaa"], ["cccc"], ["bbbb"]]);
    expect(track).toHaveBeenCalledWith("Reader", FINDINGS.map((one) => ({ id: `mine:${one.id}`, line: one.line, span: one.span })));
  });

  it("places no card by a report on another text than the view shows", async () => {
    const { track } = await typeOf("a".repeat(64));
    expect(track).toHaveBeenLastCalledWith("Reader", FINDINGS.map((one) => ({ id: `mine:${one.id}`, line: one.line, span: null })));
  });

  it.each([
    ["a report", () => says({}), false],
    ["no report", () => vi.mocked(getReading).mockResolvedValue(null), true],
    ["a report that cannot be read", () => vi.mocked(getReading).mockRejectedValue(refused("The report cannot be read.")), false],
  ])("counts as unused only while nobody has read the draft: with %s", async (_, given, unused) => {
    given();
    expect((await typeOf()).type.unused!()).toBe(unused);
  });

  it("has no rows before the editor holds the text", async () => {
    expect((await typeOf(OPENED, false)).type.rows()).toEqual([]);
  });

  it("shows each open finding beside its sentence, names the card and its age, and offers its filters", async () => {
    says({ findings: [TERM, { ...LOOSE, term: "trust" }, WRONG], settled: { bbbb: KNOWN } });
    await opened();
    expect(new Set(shownIds())).toEqual(new Set(["mine:aaaa", "mine:cccc"]));
    expect([text(dot()), dot()!.dataset.state]).toEqual(["Reader: ECE + ME, 2 h ago", "ok"]);
    await report();
    expect(chips()).toEqual(["All 2", "Wording 1", "Errors 1", "Settled 1"]);
    await chip("settled", "Reader");
    expect(shownIds()).toEqual(["mine:bbbb"]);
    await chip("correction", "Reader");
    expect(new Set(shownIds())).toEqual(new Set(["mine:bbbb", "mine:cccc"]));
  });

  it("opens a wording finding to its quote, the card's line, the reason and the words to use", async () => {
    await opened();
    const found = await openCard("aaaa");
    expect(text(found.querySelector("[data-row-toggle]"))).toBe("synchronisationwording");
    expect(text(found.querySelector("[data-where]"))).toBe("ECE + ME · line 22");
    expect(text(found.querySelector("blockquote"))).toBe(TERM.quote);
    expect(text(found)).toContain("New to this reader.");
    expect(text(found)).toContain("The card: Explain at first use: synchronisation");
    expect(text(found)).toContain("Suggested: as its last update");
    expect(buttons(found).slice(1)).toEqual(["Ask agent to fix", "Reader knows this", "Dismiss"]);
  });

  it("offers Reader knows this on a wording finding about a term alone", async () => {
    says({ findings: [LOOSE, { ...WRONG, term: "twin" }] });
    await opened();
    for (const id of ["bbbb", "cccc"]) expect(buttons(await openCard(id)).slice(1)).toEqual(["Ask agent to fix", "Dismiss"]);
    expect(text(card("bbbb").querySelector("[data-row-toggle]"))).toBe(`${LOOSE.quote}wording`);
    expect(text(card("cccc").querySelector("[data-row-toggle]"))).toBe("twincorrection");
    expect(text(card("bbbb"))).not.toContain("The card:");
  });

  it("titles a correction about no term plainly, since its quote stands right below", async () => {
    await opened();
    const wrong = await openCard("cccc");
    expect(text(wrong.querySelector("[data-row-toggle]"))).toBe("Looks wrongcorrection");
    expect(text(wrong.querySelector("blockquote"))).toBe(WRONG.quote);
  });

  it.each(["card gone", "card unreadable"] as const)("still offers Reader knows this with its %s, since the draft keeps the word", async (why) => {
    says({ states: [state("mine", { stale: true, why })] });
    await opened();
    expect(buttons(await openCard("aaaa")).slice(1)).toEqual(["Ask agent to fix", "Reader knows this", "Dismiss"]);
  });

  it("shows a model's words as text", async () => {
    const markup = "<img src=x onerror=alert(1)>";
    says({ findings: [{ ...TERM, why: markup, fix: markup, term: markup, rule: markup, quote: markup }], glossary: [{ ...LINE, definition: markup, term: markup }], notes: [markup] });
    await opened();
    const found = await openCard("aaaa");
    expect(text(found).split(markup)).toHaveLength(6);
    expect(text(await report()).split(markup)).toHaveLength(4);
    expect(document.querySelector("img")).toBeNull();
  });

  it("fills the prompt for draft-reviser with the line, the quote, the reason and the words, and sends nothing", async () => {
    await opened();
    await click(button(await openCard("aaaa"), "Ask agent to fix"));
    const lines = ["Fix one finding of a read-through with the draft-reviser skill.", `Draft: ${DRAFT}`, "Line: 22", `Quote: ${TERM.quote}`, `Why: ${TERM.why}`, `Suggested words: ${TERM.fix}`];
    expect(prompt()).toBe(lines.join("\n"));
    useAgentStore().draftText = "";
    if (card("cccc").querySelector("[data-row-toggle]")!.getAttribute("aria-expanded") === "true") await click(card("cccc").querySelector<HTMLElement>("[data-row-toggle]")!);
    await click(button(card("cccc"), "Ask agent to fix"));
    expect(prompt()).toContain("A model wrote this correction: check it before you change the text.");
  });

  it("draws a finding whose sentence has unsaved edits dashed, with its buttons off", async () => {
    await opened();
    const line = view().state.doc.line(22);
    view().dispatch({ changes: { from: line.from + 2, to: line.from + 6, insert: "model" } });
    await vi.waitFor(() => expect(card("aaaa").dataset.edited).toBe("true"));
    expect(card("aaaa").className).toContain("border-dashed");
    expect(card("cccc").dataset.edited).toBeUndefined();
    const found = await openCard("aaaa");
    expect(text(found)).toContain("edited, re-checks after save");
    expect(["Ask agent to fix", "Reader knows this", "Dismiss"].map((name) => button(found, name).disabled)).toEqual([true, true, true]);
  });

  it.each([
    ["draft", "the draft changed since"],
    ["card", "the card changed since"],
    ["earlier chapters", "what the earlier chapters teach changed since"],
    ["card gone", "its card is gone"],
    ["card unreadable", "its card cannot be used"],
  ] as const)("says of a stale report that it is for %s", async (why, said) => {
    says({ states: [state("mine", { stale: true, why })] });
    await opened();
    expect([text(dot()), dot()!.dataset.state]).toEqual([`Reader: ECE + ME, 2 h ago, ${said}`, "stale"]);
    expect(text((await report()).querySelector("[data-stale]"))).toBe(`Out of date: ${said}. Read as… reads it again.`);
  });

  it("says that a report's time is not known", async () => {
    says({ states: [state("mine", { read: null })] });
    await opened();
    expect(text(dot())).toBe("Reader: ECE + ME, age unknown");
  });

  it("shows no card and no dot when nobody has read the draft, and says how to have it read", async () => {
    vi.mocked(getReading).mockRejectedValue(NONE_YET);
    await opened();
    expect([shownIds(), dot(), alert()]).toEqual([[], null, null]);
    expect(document.querySelector("[data-read-as]")).not.toBeNull();
    expect(text((await report()).querySelector("[data-reader-none]"))).toBe("No reader has read this draft yet. Read as…, above the text in Edit view, asks for a reading.");
  });

  it("says that the report is being read, and why it could not be", async () => {
    let fail!: (error: unknown) => void;
    vi.mocked(getReading).mockImplementationOnce(() => new Promise((_, reject) => (fail = reject)));
    await opened();
    expect(text(await report())).toContain("reading the report…");
    fail(refused("The report cannot be read.", "usage"));
    await settle();
    expect(text(alert())).toBe("The report cannot be read.");
    expect(text(await report())).not.toContain("reading the report…");
    await click(button(document.querySelector("[data-reader-messages]")!, "Try again"));
    expect(alert()).toBeNull();
    expect(shownIds()).toHaveLength(3);
  });

  it("leaves out a finding whose place is gone, and says what the core notes", async () => {
    says({ gone: ["aaaa"], notes: ["2 findings are not shown: each names a paper the ledger does not hold."] });
    await opened();
    expect(new Set(shownIds())).toEqual(new Set(["mine:bbbb", "mine:cccc"]));
    expect(text(await report())).toContain("2 findings are not shown");
  });

  it("shows the newest of several cards read, and another when the Filters menu picks it", async () => {
    const theirs = readAs("ece");
    says({
      parts: [part("ece", { section: "Results", alone: true }), part("mine"), part("mine", { section: "Method" })],
      states: [state("ece", { read: hoursAgo(30) }), state("odd", { read: null }), state("mine"), state("even", { read: null })],
      findings: [...theirs.findings, ...FINDINGS],
    });
    await opened();
    expect(shownIds().every((id) => id!.startsWith("mine:"))).toBe(true);
    const pick = (await report()).querySelector<HTMLSelectElement>("[data-reader-pick]")!;
    expect([...pick.options].map((one) => one.text.trim())).toEqual(["ECE + ME, 2 h ago", "ECE, 1 d ago", "odd, age unknown", "even, age unknown"]);
    expect(text(await report())).toContain("Read: the whole draft; the section Method.");
    await change(pick, "ece");
    expect(new Set(shownIds())).toEqual(new Set(["ece:aaaa", "ece:bbbb", "ece:cccc"]));
    expect(text(dot())).toBe("Reader: ECE, 1 d ago");
    expect(text(await report())).toContain("Read: the section Results, by itself.");
  });

  it("offers no choice of card with one read, and names a card the list does not hold", async () => {
    vi.mocked(listCards).mockResolvedValue({ verb: "profile card list", command: "c", version: "1", cards: CARD_ROWS.slice(0, 1), notes: [] });
    await opened();
    expect((await report()).querySelector("[data-reader-pick]")).toBeNull();
    expect(text(dot())).toBe("Reader: mine, 2 h ago");
  });

  it("lists the glossary lines earlier chapters lack, each with Ask agent to add", async () => {
    says({ glossary: [LINE] });
    await opened();
    const line = (await report()).querySelector<HTMLElement>("[data-glossary-line]")!;
    expect(text(line)).toContain("event log, for Data: a record of each change, in order");
    await click(button(line, "Ask agent to add"));
    expect(prompt()).toBe(
      ["Add one line to an earlier chapter's glossary with the draft-reviser skill.", `Chapter: Data (${LINE.unit}, in the folder of ${DRAFT})`, "Term: event log", `Definition: ${LINE.definition}`, `The chapter explains it here: ${LINE.sentence}`].join("\n"),
    );
  });
});
