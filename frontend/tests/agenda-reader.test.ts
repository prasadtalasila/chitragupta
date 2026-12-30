import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { h, reactive } from "vue";

import type { AgendaEntry, AgendaItemEntry } from "@/api/generated/draft/dossier/status";
import { getReading } from "@/api/reader";
import { acceptSources, unacceptSources } from "@/api/sources";
import AgendaList from "@/steps/AgendaList.vue";
import { useConsoleStore } from "@/stores/console";
import { useStepsStore } from "@/stores/steps";

import { mountWithApp, unmountAll } from "./helpers";
import { settle } from "./landing-dom";
import { FINDINGS, reading } from "./reader-data";
import { card, chips, openCard, refused, report, setUpReader, shownIds } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, buttons, chip, click, opened, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), getTaught: vi.fn(), moveFindings: vi.fn(), markKnown: vi.fn(), fileAgenda: vi.fn() }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));

const item = (id: string, kind: string, summary: string, fields: Partial<AgendaItemEntry> = {}): AgendaItemEntry => ({ id, class: kind, summary, section: null, citekey: null, unattended: false, cards: [], ...fields });
const WRONG = item("cccc", "reader-correction", "twenty-eight systems: 28 of 43", { cards: ["mine", "ece"], section: "2. Trust" });
const TERM = item("aaaa", "reader-wording", "synchronisation: New", { cards: ["mine"] });
const PROSE = item("p", "prose", "A prose finding");
const agendaOf = (items: AgendaItemEntry[]): AgendaEntry => ({ path: "content/review/a.agenda.json", filed_at: "t", older_than_draft: false, items });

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
  vi.mocked(getReading).mockImplementation(async () => reading({ settled: Object.fromEntries(FINDINGS.filter((one) => accepted.has(one.id)).map((one) => [one.id, "dismissed" as const])) }));
  await mountWithApp({ setup: () => () => h(AgendaList, { ...props, onAccepted: changed }) });
  await settle();
  return { changed };
}

describe("a reader's findings on the agenda", () => {
  beforeEach(setUpReader);
  afterEach(tearDown);

  it("says Dismiss on both classes and Accept finding on the others", async () => {
    await page();
    expect(rows().map((row) => buttons(row))).toEqual([["Dismiss"], ["Dismiss"], ["Accept finding"]]);
    expect(button(rowOf("cccc"), "Dismiss").getAttribute("aria-label")).toBe("Dismiss finding: twenty-eight systems: 28 of 43");
  });

  it("names the cards whose reader found it, by their titles", async () => {
    await page();
    expect(text(rowOf("cccc").querySelector("[data-agenda-about]"))).toBe("reader-correction · 2. Trust · found by ECE + ME, ECE");
    expect(text(rowOf("aaaa").querySelector("[data-agenda-about]"))).toBe("reader-wording · found by ECE + ME");
    expect(text(rowOf("p").querySelector("[data-agenda-about]"))).toBe("prose");
  });

  it("shows a model's words as text", async () => {
    const markup = "<img src=x onerror=alert(1)>";
    await page([item("x", "reader-wording", markup, { cards: [markup] })]);
    expect(text(rows()[0]!).split(markup)).toHaveLength(3);
    expect(document.querySelector("img")).toBeNull();
  });

  it("dismisses in one click, and Undo brings it back", async () => {
    const { changed } = await page();
    await click(button(rowOf("cccc"), "Dismiss"));
    expect([acceptSources, unacceptSources].map((call) => vi.mocked(call).mock.calls)).toEqual([[[DRAFT, ["cccc"]]], []]);
    expect(rows().map((row) => row.dataset.agendaItem)).toEqual(["aaaa", "p"]);
    expect(text(answered())).toBe("Dismissed: twenty-eight systems: 28 of 43 Undo");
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
    expect(text(answered())).toBe("Dismissed: synchronisation: New Undo Not now.");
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
