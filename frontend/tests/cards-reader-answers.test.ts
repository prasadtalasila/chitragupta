import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { fileAgenda, forgetKnown, getReading, markKnown } from "@/api/reader";
import { acceptSources, unacceptSources } from "@/api/sources";
import { confirmThen } from "@/authored/confirm";
import { useStepsStore } from "@/stores/steps";

import { DISMISSED, KNOWN, LOOSE, marked, ON_CARD, readAs, reading, SINCE, TERM } from "./reader-data";
import { alert, card, dot, openCard, refused, setUpReader, shownIds, toast } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, buttons, chip, click, deferred, opened, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), getTaught: vi.fn(), markKnown: vi.fn(), forgetKnown: vi.fn(), fileAgenda: vi.fn(), FORGETS: "/api/review/reader/forgets" }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/authored/confirm", () => ({ confirmThen: vi.fn() }));

const then = (fields: Parameters<typeof reading>[0]) => vi.mocked(getReading).mockResolvedValue(reading(fields));
const settledSays = (id: string) => text(card(id).querySelector("[data-row-toggle]"));

function agendaOnFile() {
  const steps = useStepsStore();
  steps.drafts[DRAFT] = { state: "ready", entry: { agenda: { path: "a.json", filed_at: "x", older_than_draft: false, items: [] } } as never, problem: null };
  return vi.spyOn(steps, "refresh").mockResolvedValue();
}

describe("answering a reader's finding", () => {
  beforeEach(() => {
    setUpReader();
    vi.mocked(confirmThen).mockReset();
  });
  afterEach(tearDown);

  it("dismisses a wording finding by its id in one click, for its card, with Undo", async () => {
    await opened();
    const refresh = agendaOnFile();
    then({ settled: { aaaa: DISMISSED } });
    await click(button(await openCard("aaaa"), "Dismiss"));
    expect(acceptSources).toHaveBeenCalledWith(DRAFT, ["aaaa"]);
    expect(refresh).toHaveBeenCalledWith(DRAFT);
    expect(fileAgenda).not.toHaveBeenCalled();
    expect(shownIds()).not.toContain("mine:aaaa");
    expect(text(toast())).toBe("Dismissed for ECE + ME Undo");
    await chip("settled", "Reader");
    expect(settledSays("aaaa")).toBe("“synchronisation” dismissed for ECE + ME line 22");
    expect(buttons(card("aaaa")).slice(1)).toEqual(["Undo"]);
    then({});
    await click(button(toast()!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledWith(DRAFT, ["aaaa"]);
    expect(toast()).toBeNull();
    expect(shownIds()).toEqual([]);
  });

  it("dismisses a correction for every reader, and undoes it from its row", async () => {
    await opened();
    then({ settled: { cccc: DISMISSED } });
    await click(button(await openCard("cccc"), "Dismiss"));
    expect(text(toast())).toBe("Dismissed for every reader Undo");
    await chip("settled", "Reader");
    expect(settledSays("cccc")).toContain("“twenty-eight systems” dismissed for all");
    await click(button(card("cccc"), "Undo"));
    expect(unacceptSources).toHaveBeenCalledWith(DRAFT, ["cccc"]);
    const found = await openCard("cccc");
    expect(text(found)).toContain("Dismissed for every reader until this sentence changes.");
    expect(text(found.querySelector("blockquote"))).toBe("twenty-eight systems");
    expect(buttons(found).slice(1)).toEqual(["Undo"]);
    await click(button(found, "Undo"));
    expect(unacceptSources).toHaveBeenCalledTimes(2);
  });

  it("lets the message go after a few seconds", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    await click(button(await openCard("aaaa"), "Dismiss"));
    expect(toast()).not.toBeNull();
    vi.advanceTimersByTime(8000);
    await vi.waitFor(() => expect(toast()).toBeNull());
  });

  it("says why a finding was not dismissed, reads the report again, and lets the message be put away", async () => {
    vi.mocked(acceptSources).mockRejectedValueOnce(refused("No agenda item `aaaa` for this draft.", "usage"));
    await opened();
    await click(button(await openCard("aaaa"), "Dismiss"));
    expect(text(alert())).toBe("No agenda item `aaaa` for this draft.");
    expect([toast(), vi.mocked(getReading).mock.calls.length]).toEqual([null, 2]);
    await click(button(document.querySelector("[data-reader-messages]")!, "Dismiss"));
    expect(alert()).toBeNull();
  });

  it("keeps every button off while an answer is out, and says what is being done", async () => {
    const { promise, done } = deferred();
    vi.mocked(acceptSources).mockImplementationOnce(() => promise.then(() => ({ verb: "review agenda" })));
    await opened();
    const found = await openCard("aaaa");
    await click(button(found, "Dismiss"));
    expect(text(document.querySelector("[data-reader-doing]"))).toBe("Dismissing the finding at line 22…");
    expect(["Reader knows this", "Dismiss"].map((name) => button(found, name).disabled)).toEqual([true, true]);
    done();
    await vi.waitFor(() => expect(document.querySelector("[data-reader-doing]")).toBeNull());
  });

  it("keeps a term with the draft in one click, and files the agenda again", async () => {
    await opened();
    const refresh = agendaOnFile();
    then({ settled: { aaaa: KNOWN } });
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect(confirmThen).not.toHaveBeenCalled();
    expect(markKnown).toHaveBeenCalledWith(DRAFT, "mine", "aaaa");
    expect(fileAgenda).toHaveBeenCalledWith(DRAFT);
    expect(vi.mocked(fileAgenda).mock.invocationCallOrder[0]).toBeLessThan(refresh.mock.invocationCallOrder[0]!);
    expect(text(toast())).toBe("“synchronisation” is now known in this draft Undo");
    await chip("settled", "Reader");
    expect(text((await openCard("aaaa")).querySelector("[data-settled-why]"))).toBe("“synchronisation” is among the words this draft says ECE + ME knows.");
    expect(settledSays("aaaa")).toBe("“synchronisation” known in this draft line 22");
  });

  it("sends the next answer only once the agenda is filed again, which would refuse it meanwhile", async () => {
    let filed: () => void = () => undefined;
    vi.mocked(fileAgenda).mockImplementationOnce(() => new Promise((done) => (filed = done)));
    await opened();
    agendaOnFile();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    await vi.waitFor(() => expect(fileAgenda).toHaveBeenCalled());
    await click(button(await openCard("cccc"), "Dismiss"));
    expect(acceptSources).not.toHaveBeenCalled();
    filed();
    await vi.waitFor(() => expect(acceptSources).toHaveBeenCalledWith(DRAFT, ["cccc"]));
  });

  it("says that the agenda is behind when it could not be filed again", async () => {
    vi.mocked(fileAgenda).mockRejectedValue(refused("The folder cannot be written."));
    await opened();
    agendaOnFile();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    await vi.waitFor(() => expect(text(alert())).toBe("The review agenda was not filed again, so it may still list this: The folder cannot be written."));
  });

  it("says a long quote by its start alone", async () => {
    const quote = "This survey groups the sample corpus into three themes -- keeping the\ntwin true to its asset";
    then({ findings: [{ ...LOOSE, quote }], settled: { bbbb: DISMISSED } });
    await opened();
    await chip("settled", "Reader");
    expect(settledSays("bbbb")).toContain("“This survey groups the…” dismissed for ECE + ME");
    const found = await openCard("bbbb");
    expect(text(found.querySelector("blockquote"))).toBe(quote.replace("\n", " "));
    expect(text(found)).toContain("Dismissed for ECE + ME until this sentence changes.");
  });

  it("takes a word off again by its finding, beside the message and on its row", async () => {
    await opened();
    then({ settled: { aaaa: KNOWN } });
    await click(button(await openCard("aaaa"), "Reader knows this"));
    await click(button(toast()!, "Undo"));
    expect(forgetKnown).toHaveBeenCalledWith(DRAFT, "mine", "aaaa");
    expect(toast()).toBeNull();
    await chip("settled", "Reader");
    await click(button(card("aaaa"), "Undo"));
    expect(forgetKnown).toHaveBeenCalledTimes(2);
  });

  it("offers no Undo of a press that found the word there already", async () => {
    vi.mocked(markKnown).mockResolvedValueOnce(marked(false));
    await opened();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect([toast(), alert()]).toEqual([null, null]);
  });

  it("says why a word was not marked, and keeps the finding", async () => {
    vi.mocked(markKnown).mockRejectedValueOnce(refused("The agent is still working on this draft."));
    await opened();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect([text(alert()), toast()]).toEqual(["The agent is still working on this draft.", null]);
    expect(shownIds()).toContain("mine:aaaa");
  });

  it("marks a word on a sample as on any card", async () => {
    vi.mocked(getReading).mockResolvedValue(readAs("ece"));
    await opened();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect(markKnown).toHaveBeenCalledWith(DRAFT, "ece", "aaaa");
  });

  it("names the earlier chapter that marked a word, and takes it off there after one question", async () => {
    then({ settled: { aaaa: SINCE } });
    await opened();
    await chip("settled", "Reader");
    expect(settledSays("aaaa")).toBe("“synchronisation” known since What a twin is line 22");
    expect(buttons(card("aaaa")).slice(1)).toEqual([]);
    const found = await openCard("aaaa");
    expect(text(found.querySelector("[data-settled-why]"))).toBe("Known since What a twin is.");
    expect(buttons(found).slice(1)).toEqual(["Remove it there"]);
    vi.mocked(confirmThen).mockResolvedValueOnce(null);
    await click(button(found, "Remove it there"));
    expect(confirmThen).toHaveBeenCalledWith("/api/review/reader/forgets", { draft: SINCE.draft, card: "mine", forgets: "synchronisation" }, { action: "Remove it there" });
    expect(getReading).toHaveBeenCalledTimes(1);
    agendaOnFile();
    then({});
    vi.mocked(confirmThen).mockResolvedValueOnce({ payload: {}, snapshot: null, gate: null });
    await click(button(found, "Remove it there"));
    expect(getReading).toHaveBeenCalledTimes(2);
    expect([shownIds(), fileAgenda]).toEqual([[], expect.anything()]);
    await vi.waitFor(() => expect(fileAgenda).toHaveBeenCalledWith(DRAFT));
  });

  it("names a word that ends as another sense's does the way scope.md writes it", async () => {
    then({ findings: [{ ...TERM, term: "load (in another sense)" }], settled: { aaaa: SINCE } });
    await opened();
    await chip("settled", "Reader");
    vi.mocked(confirmThen).mockResolvedValueOnce(null);
    await click(button(await openCard("aaaa"), "Remove it there"));
    expect(vi.mocked(confirmThen).mock.calls[0]![1]).toMatchObject({ forgets: "load \\(in another sense)" });
  });

  it("says why a word was not taken off there", async () => {
    then({ settled: { aaaa: SINCE } });
    await opened();
    await chip("settled", "Reader");
    vi.mocked(confirmThen).mockRejectedValueOnce(refused("The agent is still working on this draft."));
    await click(button(await openCard("aaaa"), "Remove it there"));
    expect(text(alert())).toBe("The agent is still working on this draft.");
  });

  it("says that the card lists a term, which is changed on the card", async () => {
    then({ settled: { aaaa: ON_CARD } });
    await opened();
    await chip("settled", "Reader");
    expect(settledSays("aaaa")).toBe("“synchronisation” under Use freely line 22");
    const found = await openCard("aaaa");
    expect(text(found.querySelector("[data-settled-why]"))).toBe("“synchronisation” is under Use freely on the card ECE + ME.");
    expect(buttons(found).slice(1)).toEqual([]);
  });

  it("says that a word means something else here", async () => {
    then({ findings: [{ ...TERM, sense: "other" }] });
    await opened();
    expect(text((await openCard("aaaa")).querySelector("[data-sense]"))).toBe("The reader knows this word in another sense.");
  });

  it("calls the draft's own reader so", async () => {
    vi.mocked(getReading).mockResolvedValue(readAs("draft-reader", { settled: { aaaa: KNOWN } }));
    await opened();
    expect(text(dot())).toMatch(/^Reader: This draft's reader, /);
    const wrong = await openCard("cccc");
    expect(text(wrong.querySelector("[data-where]"))).toMatch(/^This draft's reader · /);
    await click(button(await openCard("bbbb"), "Dismiss"));
    expect(text(toast())).toBe("Dismissed for this draft's reader Undo");
    await chip("settled", "Reader");
    expect(text((await openCard("aaaa")).querySelector("[data-settled-why]"))).toBe("“synchronisation” is among the words this draft says this draft's reader knows.");
    expect(text(card("aaaa"))).toContain("The reader: Explain at first use: synchronisation");
  });
});
