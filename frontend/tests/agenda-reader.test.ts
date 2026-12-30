import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, reactive } from "vue";

import type { AgendaItemEntry } from "@/api/generated/draft/dossier/status";
import { listCards } from "@/api/profile";
import { getReading } from "@/api/reader";
import { acceptSources, unacceptSources } from "@/api/sources";
import AgendaList from "@/steps/AgendaList.vue";
import { useConsoleStore } from "@/stores/console";
import { useProfileStore } from "@/stores/profile";
import { useStepsStore } from "@/stores/steps";

import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { agendaOf, item, PROSE, TERM, WRONG } from "./agenda-reader-data";
import { cardRow, DISMISSED, FINDINGS, reading } from "./reader-data";
import { card, chips, openCard, refused, report, setUpReader, shownIds } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, buttons, chip, click, opened, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), getTaught: vi.fn(), markKnown: vi.fn(), forgetKnown: vi.fn(), fileAgenda: vi.fn() }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));

const rows = () => [...document.querySelectorAll<HTMLElement>("[data-agenda-item]")];
const rowOf = (id: string) => rows().find((found) => found.dataset.agendaItem === id)!;
const answered = () => document.querySelector<HTMLElement>("[data-agenda-answered]");

// The report and the agenda of one server: an accepted id settles in the one and leaves the other.
async function page(items = [WRONG, TERM, PROSE]) {
  const accepted = new Set<string>();
  const props = reactive({ agenda: agendaOf(items), draft: DRAFT });
  const changed = vi.fn(() => void (props.agenda = agendaOf(items.filter((one) => !accepted.has(one.id)))));
  vi.mocked(acceptSources).mockImplementation(async (_, ids) => (ids.forEach((id) => accepted.add(id)), { verb: "review agenda", command: "python -m chitragupta.review agenda x" }));
  vi.mocked(unacceptSources).mockImplementation(async (_, ids) => (ids.forEach((id) => accepted.delete(id)), { verb: "review agenda", command: "python -m chitragupta.review agenda x" }));
  vi.mocked(getReading).mockImplementation(async () => reading({ settled: Object.fromEntries(FINDINGS.filter((one) => accepted.has(one.id)).map((one) => [one.id, DISMISSED])) }));
  await mountWithApp({ setup: () => () => h(AgendaList, { ...props, onAccepted: changed }) });
  await settle();
  changed.mockClear();
  return { changed, show: (found: AgendaItemEntry[]) => void (props.agenda = agendaOf(found)) };
}

describe("a reader's findings on the agenda", () => {
  beforeEach(setUpReader);
  afterEach(tearDown);

  it("says Dismiss on both classes and Accept finding on the others", async () => {
    await page();
    expect(rows().map((row) => buttons(row))).toEqual([["Dismiss"], ["Dismiss"], ["Accept finding"]]);
    expect(button(rowOf("cccc"), "Dismiss").getAttribute("aria-label")).toBe("Dismiss finding: twenty-eight systems described as twins");
  });

  it("names the cards whose reader found it, by their titles", async () => {
    await page();
    expect(text(rowOf("cccc").querySelector("[data-agenda-about]"))).toBe("reader-correction · 2. Trust · found by ECE + ME, ECE");
    expect(text(rowOf("aaaa").querySelector("[data-agenda-about]"))).toBe("reader-wording · found by ECE + ME");
    expect(text(rowOf("p").querySelector("[data-agenda-about]"))).toBe("prose");
  });

  it("names a card by its file while the cards cannot be read, or once it is gone", async () => {
    vi.mocked(listCards).mockRejectedValueOnce(refused("The folder cannot be read."));
    await page();
    expect(text(rowOf("aaaa").querySelector("[data-agenda-about]"))).toBe("reader-wording · found by mine");
    vi.mocked(listCards).mockResolvedValue({ verb: "profile card list", command: "c", version: "1", cards: [], notes: [] });
    await useProfileStore().load();
    await settle();
    expect(text(rowOf("aaaa").querySelector("[data-agenda-about]"))).toBe("reader-wording · found by mine");
  });

  it("tells two cards of one title apart by their files", async () => {
    vi.mocked(listCards).mockResolvedValue({ verb: "profile card list", command: "c", version: "1", cards: [cardRow("mine", "ECE"), cardRow("ece", "ECE")], notes: [] });
    await page();
    expect(text(rowOf("cccc").querySelector("[data-agenda-about]"))).toContain("found by ECE (mine), ECE (ece)");
  });

  it("gives the whole quote, the whole reason and the suggested words, and leaves the other classes as they are", async () => {
    await page();
    expect([...rowOf("cccc").querySelectorAll("blockquote, [data-agenda-why], [data-agenda-fix]")].map((found) => text(found))).toEqual(["twenty-eight systems described as twins", "Twenty-eight of forty is 70 %, and the text says most.", "Suggested: twenty-eight of the forty"]);
    expect(text(rowOf("cccc"))).not.toContain("28 of 43");
    expect(text(rowOf("aaaa").querySelector("[data-agenda-term]"))).toBe("synchronisation");
    expect(rowOf("cccc").querySelector("[data-agenda-term]")).toBeNull();
    expect(text(rowOf("p").querySelector("p"))).toBe("A prose finding");
  });

  it("says when the reader knows the word in another sense", async () => {
    await page([{ ...TERM, reading: { ...TERM.reading!, sense: "other" } }, WRONG]);
    expect(rows().map((row) => row.querySelector("[data-agenda-sense]")?.textContent)).toEqual(["The reader knows this word in another sense.", undefined]);
  });

  it("falls back on the summary of an agenda that holds no more", async () => {
    await page([item("old", "reader-wording", "broker: New")]);
    expect([text(rows()[0]!.querySelector("p")), buttons(rows()[0]!)]).toEqual(["broker: New", ["Dismiss"]]);
  });

  it("shows a model's words as text", async () => {
    const markup = "<img src=x onerror=alert(1)>";
    await page([item("x", "reader-wording", markup, { reading: { cards: [markup], term: markup, sense: null, quote: markup, why: markup, fix: markup } })]);
    expect(text(rows()[0]!).split(markup)).toHaveLength(6);
    expect(document.querySelector("img")).toBeNull();
  });

  it("dismisses in one click, and Undo brings it back", async () => {
    const { changed } = await page();
    await click(button(rowOf("cccc"), "Dismiss"));
    expect([acceptSources, unacceptSources].map((call) => vi.mocked(call).mock.calls)).toEqual([[[DRAFT, ["cccc"]]], []]);
    expect(rows().map((row) => row.dataset.agendaItem)).toEqual(["aaaa", "p"]);
    expect(text(answered())).toBe("Dismissed: twenty-eight systems described as twins Undo");
    expect(document.querySelector("[role=dialog]")).toBeNull();
    await click(button(answered()!, "Undo"));
    expect(vi.mocked(unacceptSources).mock.calls).toEqual([[DRAFT, ["cccc"]]]);
    expect([rows().map((row) => row.dataset.agendaItem), answered(), changed.mock.calls.length]).toEqual([["cccc", "aaaa", "p"], null, 2]);
  });

  it("says what was refused, by the finding and by its Undo", async () => {
    await page();
    vi.mocked(acceptSources).mockRejectedValueOnce(refused("The draft is held."));
    await click(button(rowOf("aaaa"), "Dismiss"));
    expect(text(rowOf("aaaa").querySelector("[role=status]"))).toBe("The draft is held.");
    expect(useConsoleStore().entries.at(-1)).toMatchObject({ failed: true });
    await click(button(rowOf("aaaa"), "Dismiss"));
    vi.mocked(unacceptSources).mockRejectedValueOnce(refused("Not now."));
    await click(button(answered()!, "Undo"));
    expect(text(answered())).toBe("Dismissed: synchronisation Undo Not now.");
  });

  it("leaves the line where the row was, with the focus on its Undo, and gives both back to the row", async () => {
    await page();
    const order = () => [...document.querySelectorAll<HTMLElement>("[data-agenda-item], [data-agenda-answered]")].map((found) => found.dataset.agendaItem ?? "line");
    await click(button(rowOf("aaaa"), "Dismiss"));
    expect(order()).toEqual(["cccc", "line", "p"]);
    expect(document.activeElement).toBe(button(answered()!, "Undo"));
    await click(button(answered()!, "Undo"));
    expect(order()).toEqual(["cccc", "aaaa", "p"]);
    expect(document.activeElement).toBe(button(rowOf("aaaa"), "Dismiss"));
  });

  it("leaves the focus where the person took it while an Undo was out", async () => {
    await page();
    await click(button(rowOf("aaaa"), "Dismiss"));
    let done: () => void = () => undefined;
    const undone = vi.mocked(unacceptSources).getMockImplementation()!;
    vi.mocked(unacceptSources).mockImplementationOnce((draft, ids) => new Promise((free) => (done = () => free(undone(draft, ids)))));
    await click(button(answered()!, "Undo"));
    button(rowOf("cccc"), "Dismiss").focus();
    done();
    await settle();
    expect(rows()).toHaveLength(3);
    expect(document.activeElement).toBe(button(rowOf("cccc"), "Dismiss"));
  });

  it("stands at the end for the last row, and alone when the list is empty", async () => {
    await page([PROSE, TERM]);
    await click(button(rowOf("aaaa"), "Dismiss"));
    expect(answered()!.closest("li")!.nextElementSibling).toBeNull();
    expect(answered()!.closest("li")!.previousElementSibling).toBe(rowOf("p"));
    unmountAll();
    await page([TERM]);
    await click(button(rowOf("aaaa"), "Dismiss"));
    expect([rows().length, answered() === null]).toEqual([0, false]);
  });

  it("drops the line once its finding is back by another route", async () => {
    const { show } = await page();
    await click(button(rowOf("cccc"), "Dismiss"));
    show([TERM, PROSE]);
    await settle();
    expect(answered()).not.toBeNull();
    show([WRONG, TERM, PROSE]);
    await settle();
    expect([answered(), rows().length]).toEqual([null, 3]);
  });

  it("takes one answer at a time", async () => {
    await page();
    let done: () => void = () => undefined;
    vi.mocked(acceptSources).mockImplementationOnce(() => new Promise((free) => (done = () => free({}))));
    await click(button(rowOf("aaaa"), "Dismiss"));
    await click(button(rowOf("cccc"), "Dismiss"));
    expect(acceptSources).toHaveBeenCalledTimes(1);
    done();
    await settle();
    vi.mocked(unacceptSources).mockImplementationOnce(() => new Promise((free) => (done = () => free({}))));
    await click(button(answered()!, "Undo"));
    await click(button(answered()!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledTimes(1);
    done();
    await settle();
    await click(button(rowOf("cccc"), "Dismiss"));
    expect(acceptSources).toHaveBeenCalledTimes(2);
  });

  it("settles beside the draft what was dismissed there, and lists it no more once dismissed beside the draft", async () => {
    await page();
    await click(button(rowOf("cccc"), "Dismiss"));
    unmountAll();
    await opened();
    expect(new Set(shownIds())).toEqual(new Set(["mine:aaaa", "mine:bbbb"]));
    await report();
    expect(chips()).toContain("Settled 1");
    await chip("settled", "Reader");
    expect(text(card("cccc"))).toContain("dismissed for all");
    await chip("all", "Reader");
    const refresh = vi.spyOn(useStepsStore(), "refresh").mockResolvedValue();
    await click(button(await openCard("aaaa"), "Dismiss"));
    expect(vi.mocked(acceptSources).mock.lastCall).toEqual([DRAFT, ["aaaa"]]);
    await vi.waitFor(() => expect(refresh).toHaveBeenCalledWith(DRAFT));
  });
});
