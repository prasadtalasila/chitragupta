import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, reactive } from "vue";

import { saveDraftText } from "@/api/draftText";
import type { VerbatimCard } from "@/api/generated/review/verbatim-cards";
import { getVerbatimCards } from "@/api/verbatim";
import type { CardType } from "@/cards/types";
import { useVerbatimRuns } from "@/cards/verbatim/runs";
import type { VerbatimRow } from "@/cards/verbatim/context";
import { useVerbatimType } from "@/cards/verbatimType";

import { FACTORY, INTEROP, SYNC } from "./corpus-data";
import { mountWithApp } from "./helpers";
import { settle } from "./landing-dom";
import { DRAFT } from "./sources-data";
import { button, buttons, chip, click, disk, opened, tearDown, text, view } from "./sources-dom";
import { accepted, by, CARDS, COPIED, EMBED, keyFor, restatements, TEXT, verbatim } from "./verbatim-data";
import { alert, card, chips, dot, fold, GONE, OFFLINE, openCard, report, setUpVerbatim, shownIds, status } from "./verbatim-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(real.saveDraftText) };
});

const DIGEST = "A review digest is copied source text by design: no cards.";
const EDITED = "edited, re-checks after save";
const blocks = (within: Element) => [...within.querySelectorAll("blockquote")].map((found) => text(found));
const heads = (within: Element) => [...within.querySelectorAll("[data-block-head]")].map((found) => text(found));

describe("the Verbatim card type", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  it("is named Verbatim in both views, filters Open first, and ranks copied above near copy above restated above accepted", async () => {
    let type!: CardType<VerbatimRow>;
    const editor = { track: vi.fn(), unsaved: () => false, saved: () => false, selectClaim: vi.fn() };
    const source = reactive({ draft: DRAFT, editor, revision: 0, saves: 0, reads: 1, enabled: true, expect: "e".repeat(64) });
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: accepted("copied") }));
    await mountWithApp({ setup: () => ((type = useVerbatimType(source)), () => h("div")) });
    await vi.waitFor(() => expect(type.rows()).toHaveLength(6));
    expect([type.name, type.views, type.multi, type.additive, type.tracked]).toEqual(["Verbatim", ["edit", "read"], true, true, true]);
    expect(type.filters.map((filter) => [filter.key, filter.label])).toEqual([
      ["open", "Open"],
      ["cited", "Cited"],
      ["accepted", "Done"],
    ]);
    expect(type.rows().map((row) => [row.id, row.worst])).toEqual([0, 2.6, 2.55, 2.55, 2.3, 2.3].map((worst, index) => [keyFor(CARDS[index]!), worst]));
    expect(type.rows().map((row) => row.hide)).toEqual([undefined, ...CARDS.slice(1).map((one) => one.id)]);
    expect(type.filters.map((filter) => type.rows().filter(filter.test).length)).toEqual([4, 1, 1]);
    expect(editor.track).toHaveBeenCalledWith("Verbatim", CARDS.map((one) => ({ id: keyFor(one), line: one.line, span: one.span })));
  });

  it("shows Open alone by default and adds Cited and Done on request, each row badged", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: accepted("bare") }));
    await opened();
    expect(getVerbatimCards).toHaveBeenCalledWith(DRAFT);
    await report();
    expect(chips()).toEqual(["Open 4", "Cited 1", "Done 1"]);
    expect(new Set(shownIds())).toEqual(new Set(["copied", "gapped", "near", "restated"]));
    await chip("cited", "Verbatim");
    await chip("accepted", "Verbatim");
    expect(shownIds()).toHaveLength(6);
    const badge = (id: string) => text(card(id).querySelector("[data-row-toggle] > :last-child"));
    expect(["copied", "bare", "gapped", "near", "cited", "restated"].map(badge)).toEqual(["copied", "accepted", "near copy", "near copy", "restated, cited", "restated"]);
  });

  it("shows a copied passage once, with its paper in full, and its four actions", async () => {
    await opened();
    const copied = await openCard("copied");
    expect(heads(copied)).toEqual(["Draft and source: the same 13 words"]);
    expect(blocks(copied)).toEqual([COPIED.replace("\n", " ")]);
    expect(text(copied.querySelector("[data-where]"))).toBe("sample_dt_overview_2024 · p. 5 · this paragraph cites the paper");
    expect(copied.querySelector("[data-also]")).toBeNull();
    expect(copied.querySelector("[data-no-quote]")).toBeNull();
    expect(buttons(copied).slice(1)).toEqual(["Quote it", "See source", "Accept", "Rephrase"]);
  });

  it("says a copied passage whose paragraph cites nothing needs its citation first, and names the other papers", async () => {
    await opened();
    const bare = await openCard("bare");
    expect(text(bare.querySelector("[data-where]"))).toBe(`${INTEROP} · pp. 5-6 · this paragraph does not cite the paper`);
    expect(text(bare.querySelector("[data-also]"))).toBe(`The same words are in ${FACTORY}, p. 10; ${SYNC}, pp. 2-3.`);
    expect(text(bare.querySelector("[data-no-quote]"))).toBe("Add the citation first");
    expect(buttons(bare).slice(1)).toEqual(["See source", "Accept", "Rephrase"]);
  });

  it("says when only another matching paper is cited, and asks for the shown one's citation", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: by("bare", { cites_source: true }) }));
    await opened();
    const bare = await openCard("bare");
    expect(text(bare.querySelector("[data-where]"))).toBe(`${INTEROP} · pp. 5-6 · this paragraph cites another paper the passage matches`);
    expect(text(bare.querySelector("[data-no-quote]"))).toBe("Add the citation first");
  });

  it("gives the same words twice on one line a card each, and quotes the one chosen", async () => {
    const words = "only through manual steps";
    const line = "It moves only through manual steps, and only through manual steps.";
    disk.text = line;
    const at = (from: number): VerbatimCard["span"] => ({ from_line: 1, from_col: from, to_line: 1, to_col: from + words.length });
    const quote = { match: words, text: `"${words}"` };
    const cards = [at(line.indexOf(words)), at(line.lastIndexOf(words))].map((span) => ({ ...CARDS[0]!, line: 1, span, quote }));
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards }));
    await opened();
    const drawn = [...document.querySelectorAll<HTMLElement>("[data-verbatim-card]")];
    expect(drawn.map((each) => each.dataset.verbatimCard)).toEqual(cards.map(keyFor));
    if (!button(drawn[1]!, "Quote it")) await click(drawn[1]!.querySelector<HTMLElement>("[data-row-toggle]")!);
    await click(button(drawn[1]!, "Quote it"));
    expect(view().state.doc.toString()).toBe('It moves only through manual steps, and "only through manual steps".');
  });

  it("says a quoted passage is already in quotation marks, and nothing where a cited one cannot be quoted", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: by("bare", { quoted: true }).map((one) => (one.id === "copied" ? { ...one, quote: null } : one)) }));
    await opened();
    expect(text((await openCard("bare")).querySelector("[data-no-quote]"))).toBe("Already in quotation marks");
    expect((await openCard("copied")).querySelector("[data-no-quote]")).toBeNull();
  });

  it("shows a near copy's one text when the source's is not known, and both when it is", async () => {
    await opened();
    const gapped = await openCard("gapped");
    expect(heads(gapped)).toEqual(["12 words match the source, in order"]);
    expect(blocks(gapped)).toHaveLength(1);
    expect(gapped.querySelector("[data-no-quote]")).toBeNull();
    expect(heads(await openCard("near"))).toEqual(["Draft", "Source"]);
  });

  it("sets a restatement's two texts apart, marks as elements, and the source's own markup as text", async () => {
    await opened();
    await chip("cited", "Verbatim");
    const cited = await openCard("cited");
    expect(heads(cited)).toEqual(["Draft", "Source"]);
    expect(blocks(cited)).toEqual(["both during slow thermal drift that never crossed", "<b>Always</b> during gradual drift"]);
    const [draft, source] = [...cited.querySelectorAll("blockquote")];
    expect([...draft!.querySelectorAll("strong")].map((found) => found.textContent)).toEqual(["slow thermal"]);
    expect([...source!.querySelectorAll("strong")].map((found) => found.textContent)).toEqual(["gradual"]);
    expect([...source!.querySelectorAll("em")].map((found) => found.textContent)).toEqual(["<b>Always</b>"]);
    expect(cited.querySelector("b")).toBeNull();
  });

  it("puts quotation marks round the passage alone, saves nothing, and leaves only Rephrase", async () => {
    await opened();
    await click(button(await openCard("copied"), "Quote it"));
    expect(view().state.doc.toString()).toBe(TEXT.replace(COPIED, `"${COPIED}"`));
    expect(saveDraftText).not.toHaveBeenCalled();
    const copied = await openCard("copied");
    expect(copied.dataset.edited).toBe("true");
    expect(copied.className).toContain("border-dashed");
    expect(text(copied)).toContain(EDITED);
    expect(["Quote it", "See source", "Accept", "Rephrase"].map((name) => button(copied, name).disabled)).toEqual([true, true, true, false]);
    await click(button(copied, "Rephrase"));
    const { from, to } = view().state.selection.main;
    expect(view().state.sliceDoc(from, to)).toBe(`"${COPIED}"`);
  });

  it("quotes from a closed row too, and says when the words there are no longer the passage's", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: by("copied", { quote: { match: "other words", text: '"other words"' } }) }));
    await opened();
    await click(button(await fold("copied"), "Quote it"));
    expect(view().state.doc.toString()).toBe(TEXT);
    expect(text(card("copied").querySelector("[role=alert]"))).toBe("The passage no longer reads as it did; nothing was changed.");
    await openCard("copied");
    expect(text(card("copied").querySelector("[role=alert]"))).toBe("The passage no longer reads as it did; nothing was changed.");
  });

  it("lets the word about a passage it could not quote go once the cards are read again", async () => {
    vi.mocked(getVerbatimCards).mockImplementation(async () => verbatim({ cards: by("copied", { quote: { match: "other words", text: '"other words"' } }) }));
    await opened();
    await click(button(await openCard("copied"), "Quote it"));
    expect(card("copied").querySelector("[role=alert]")).not.toBeNull();
    useVerbatimRuns().finished[DRAFT] = 1;
    await settle();
    expect(card("copied").querySelector("[role=alert]")).toBeNull();
  });

  it("offers a closed row its first action, and none once it is edited", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: accepted("restated") }));
    await opened();
    await chip("accepted", "Verbatim");
    const quick = async (id: string) => buttons(await fold(id)).slice(1);
    expect(await quick("copied")).toEqual(["Quote it"]);
    expect(await quick("bare")).toEqual(["See source"]);
    expect(await quick("restated")).toEqual(["Unaccept"]);
    view().dispatch({ changes: { from: TEXT.indexOf("Marking"), insert: "Always " } });
    view().dispatch({ changes: { from: TEXT.indexOf("three themes"), to: TEXT.indexOf("three themes") + 5, insert: "four" } });
    await vi.waitFor(() => expect(card("bare").dataset.edited).toBe("true"));
    expect(buttons(await fold("bare")).slice(1)).toEqual([]);
    const edited = card("bare");
    await openCard("bare");
    expect(edited.querySelector("[data-where]")).toBeNull();
    expect(buttons(edited).slice(1)).toEqual(["See source", "Accept", "Rephrase"]);
  });

  it("shows an accepted and edited row as edited, its Unaccept waiting", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: accepted("copied") }));
    await opened();
    await chip("accepted", "Verbatim");
    view().dispatch({ changes: { from: TEXT.indexOf("exchanges"), insert: "always " } });
    await vi.waitFor(() => expect(card("copied").dataset.edited).toBe("true"));
    expect(buttons(await fold("copied")).slice(1)).toEqual([]);
    const copied = await openCard("copied");
    expect(buttons(copied).slice(1)).toEqual(["See source", "Unaccept", "Rephrase"]);
    expect([button(copied, "Unaccept").disabled, button(copied, "Rephrase").disabled]).toEqual([true, false]);
  });

  it("selects the passage on Rephrase", async () => {
    await opened();
    await click(button(await openCard("near"), "Rephrase"));
    const { from, to } = view().state.selection.main;
    expect(view().state.sliceDoc(from, to)).toBe("A twin is only as trustworthy as its last synchronisation");
  });

  it("draws the reason and no cards for a digest", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ note: DIGEST, cards: [] }));
    await opened();
    const capsule = document.querySelector<HTMLElement>('[data-type-chip="Verbatim"]')!;
    expect([capsule.className.includes("border-dashed"), capsule.title]).toEqual([true, "Verbatim: none for this draft"]);
    expect(dot()).toBeUndefined();
    const said = await report();
    expect(text(said.querySelector("[data-verbatim-note]"))).toBe(DIGEST);
    expect(button(said, "Run verbatim…")).toBeUndefined();
  });
});

describe("the Verbatim status and report", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  const RAN = "Copied wording re-checks after each save · restatements checked by the last full run";
  it.each([
    ["the last run's age", {}, "Verbatim 2 d", "ok", [RAN]],
    ["restatements of an unknown age", { run_at: null }, "Verbatim: age unknown", "stale", [RAN]],
    ["how many changed", { changed: 3 }, "Verbatim: 3 changed", "stale", [RAN, "3 restatements no longer match the draft."]],
    ["one that changed", { changed: 1, run_at: null }, "Verbatim: 1 changed", "stale", [RAN, "1 restatement no longer matches the draft."]],
    ["a tier that never ran, with the core's reason", { run_at: null, not_run: [EMBED] }, "Verbatim none", "none", ["Copied wording re-checks after each save · restatements not checked", EMBED.reason]],
    ["a run that read part of the corpus, with the core's reason", { not_run: [{ ...EMBED, reason: "two papers have no vectors", partial: true }] }, "Verbatim 2 d", "ok", [RAN, "two papers have no vectors"]],
  ])("says %s", async (_, fields, said, state, lines) => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ restatements: restatements(fields) }));
    await opened();
    expect([status(), dot()]).toEqual([said, state]);
    expect([...(await report()).querySelectorAll("[data-verbatim-report] p")].map((found) => text(found))).toEqual(lines);
  });

  it("says it is checking until the first answer, over an editor that can be typed in", async () => {
    vi.mocked(getVerbatimCards).mockReturnValue(new Promise(() => undefined));
    await opened();
    expect([status(), dot()]).toEqual(["Verbatim checking…", "busy"]);
    expect(text((await report()).querySelector("[role=status]"))).toBe("checking the wording…");
    view().dispatch({ changes: { from: 0, insert: "Typed. " } });
    expect(view().state.doc.toString()).toContain("Typed. ");
  });

  it("keeps the panel in sight with no card in it, so a run can be asked for", async () => {
    vi.mocked(getVerbatimCards).mockResolvedValue(verbatim({ cards: [] }));
    await opened();
    expect(status()).toBe("Verbatim 2 d");
    expect(button(await report(), "Run verbatim…")).toBeDefined();
  });

  it("says when the cards cannot be read, with no status and nothing to run", async () => {
    vi.mocked(getVerbatimCards).mockRejectedValue(GONE);
    await opened();
    expect(text(alert())).toBe(OFFLINE);
    expect(dot()).toBeUndefined();
    expect(text((await report()).querySelector("[data-verbatim-report]"))).toBe("");
  });

  it("never reads the cards for a dossier file, not even when a run of its draft ends", async () => {
    await opened({ draft: DRAFT, name: "scope.md" });
    useVerbatimRuns().finished[DRAFT] = 1;
    await settle();
    expect(getVerbatimCards).not.toHaveBeenCalled();
    expect(document.querySelector('[data-type-chip="Verbatim"]')).toBeNull();
  });
});
