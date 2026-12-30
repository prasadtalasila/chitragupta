import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import { askConfirm, postAuthored } from "@/api/authored";
import { getCard, listCards, saveCard } from "@/api/profile";
import { fileAgenda, getReading, markKnown, moveFindings } from "@/api/reader";
import { acceptSources, unacceptSources } from "@/api/sources";
import { useStepsStore } from "@/stores/steps";

import { CARD_TEXT, LOOSE, part, readAs, reading, shownCard, TERM, wrote } from "./reader-data";
import { alert, card, NONE_YET, openCard, refused, runs, setUpReader, shownIds, toast } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, buttons, chip, click, deferred, opened, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), getTaught: vi.fn(), moveFindings: vi.fn(), markKnown: vi.fn(), fileAgenda: vi.fn() }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/authored", () => ({ askConfirm: vi.fn(), postAuthored: vi.fn() }));

const then = (fields: Parameters<typeof reading>[0]) => vi.mocked(getReading).mockResolvedValue(reading(fields));
const HELD = { text: "t", free: [], remind: [], explain: [] };
const dialog = () => document.querySelector<HTMLElement>("[data-copy-card]");
const settledSays = (id: string) => text(card(id).querySelector("[data-row-toggle]"));

function agendaOnFile() {
  const steps = useStepsStore();
  steps.drafts[DRAFT] = { state: "ready", entry: { agenda: { path: "a.json", filed_at: "x", older_than_draft: false, items: [] } } as never, problem: null };
  return vi.spyOn(steps, "refresh").mockResolvedValue();
}

describe("answering a reader's finding", () => {
  beforeEach(() => {
    setUpReader();
    vi.mocked(askConfirm).mockResolvedValue({ expect: "e".repeat(64), blocked: false } as never);
    vi.mocked(postAuthored).mockResolvedValue({ payload: wrote("profile card copy") } as never);
  });
  afterEach(tearDown);

  it("dismisses a wording finding by its id in one click, for its card, with Undo", async () => {
    await opened();
    const refresh = agendaOnFile();
    then({ settled: { aaaa: "dismissed" } });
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
    then({ settled: { cccc: "dismissed" } });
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

  it("moves a term of the author's own card to Use freely, and files the agenda again", async () => {
    await opened();
    const refresh = agendaOnFile();
    then({ settled: { aaaa: "known" } });
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect(dialog()).toBeNull();
    expect(markKnown).toHaveBeenCalledWith("mine", ["synchronisation"]);
    expect(moveFindings).not.toHaveBeenCalled();
    expect(fileAgenda).toHaveBeenCalledWith(DRAFT);
    expect(vi.mocked(fileAgenda).mock.invocationCallOrder[0]).toBeLessThan(refresh.mock.invocationCallOrder[0]!);
    expect(text(toast())).toBe("“synchronisation” is now under Use freely Undo");
    await chip("settled", "Reader");
    expect(text(await openCard("aaaa"))).toContain("“synchronisation” is under Use freely on ECE + ME.");
    expect(settledSays("aaaa")).toBe("“synchronisation” is under Use freely line 22");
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

  it("puts the card back as it was on Undo, when nothing changed it since", async () => {
    await opened();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    vi.mocked(getCard).mockResolvedValue(shownCard("mine", "changed", "2"));
    await click(button(toast()!, "Undo"));
    expect(saveCard).toHaveBeenCalledWith("mine", CARD_TEXT, "2".repeat(64));
    expect(toast()).toBeNull();
  });

  it.each([
    [{ remind: [], explain: ["synchronisation"] }, "## Explain at first use\n- broker\n- synchronisation\n"],
    [{ remind: ["synchronisation"], explain: [] }, "## Remind in one clause\n- synchronisation\n\n## Explain at first use\n- broker\n"],
    [{ remind: [], explain: [] }, "## Explain at first use\n- broker\n"],
  ])("takes a known term back to the list it was read in: %j", async (lists, ending) => {
    const text_ = "# M\n\n## Reader\nx\n\n## Use freely\n- calculus\n- Synchronisation\n\n## Explain at first use\n- broker\n";
    vi.mocked(getCard).mockResolvedValue(shownCard("mine", text_));
    then({ settled: { aaaa: "known" }, parts: [part("mine", { basis: { text: "t", free: [], ...lists } })] });
    await opened();
    await chip("settled", "Reader");
    await click(button(card("aaaa"), "Undo"));
    expect(saveCard).toHaveBeenCalledWith("mine", `# M\n\n## Reader\nx\n\n## Use freely\n- calculus\n\n${ending}`, "1".repeat(64));
  });

  it("says a long quote by its start alone", async () => {
    const quote = "This survey groups the sample corpus into three themes -- keeping the\ntwin true to its asset";
    then({ findings: [{ ...LOOSE, quote }], settled: { bbbb: "dismissed" } });
    await opened();
    await chip("settled", "Reader");
    expect(settledSays("bbbb")).toContain("“This survey groups the…” dismissed for ECE + ME");
    const found = await openCard("bbbb");
    expect(text(found.querySelector("blockquote"))).toBe(quote.replace("\n", " "));
    expect(text(found)).toContain("Dismissed for ECE + ME until this sentence changes.");
  });

  it("takes the term out on Undo when a first try had marked it and only its answer was lost", async () => {
    const known = CARD_TEXT.replace("- calculus\n", "- calculus\n- synchronisation\n").replace("### software\n- synchronisation\n", "### software\n");
    await opened();
    vi.mocked(getCard).mockResolvedValue(shownCard("mine", known, "2"));
    await click(button(await openCard("aaaa"), "Reader knows this"));
    await click(button(toast()!, "Undo"));
    expect(saveCard).toHaveBeenCalledWith("mine", `${CARD_TEXT.replace("- synchronisation\n", "")}- synchronisation\n`, "2".repeat(64));
  });

  it("names the Save when an Undo could not write the card", async () => {
    await opened();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    vi.mocked(saveCard).mockRejectedValueOnce(new Refusal("500", "boom", null, true));
    await click(button(toast()!, "Undo"));
    expect(text(alert())).toBe("The Save failed (500: boom).");
  });

  it("changes no card on Undo when the report that says where the term was is gone", async () => {
    await opened();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    vi.mocked(getReading).mockRejectedValue(NONE_YET);
    await runs(`python -m chitragupta.review reader ${DRAFT} --card mine`);
    vi.mocked(getCard).mockResolvedValue(shownCard("mine", "changed", "9"));
    await click(button(toast()!, "Undo"));
    expect(text(alert())).toBe("The reader report is gone, so the list this term came from is not known. Move the term on the card itself, under Profiles.");
    expect(saveCard).not.toHaveBeenCalled();
  });

  it("offers no Undo for a term the card used freely when the draft was read, whose line the person wrote", async () => {
    then({ settled: { aaaa: "known" }, parts: [part("mine", { basis: { ...HELD, free: ["synchronisation"] } })] });
    await opened();
    await chip("settled", "Reader");
    expect(buttons(card("aaaa")).slice(1)).toEqual([]);
    expect(buttons(await openCard("aaaa")).slice(1)).toEqual([]);
  });

  it("judges a term by the part its finding was read in, and offers no Undo when the report lacks that part", async () => {
    const findings = [TERM, { ...TERM, id: "bbbb", section: "Trust", nth: 1 }, { ...TERM, id: "cccc", section: "Cost", nth: 1 }];
    const later = part("mine", { section: "Trust", nth: 1, basis: { ...HELD, free: ["synchronisation"] } });
    then({ findings, settled: { aaaa: "known", bbbb: "known", cccc: "known" }, parts: [part("mine"), later] });
    await opened();
    await chip("settled", "Reader");
    expect(["aaaa", "bbbb", "cccc"].map((id) => buttons(card(id)).slice(1))).toEqual([["Undo"], [], []]);
  });

  it("offers no Undo beside its message when the term was under Use freely before the press", async () => {
    then({ parts: [part("mine", { basis: { ...HELD, free: ["synchronisation"] } })] });
    await opened();
    vi.mocked(getCard).mockResolvedValue(shownCard("mine", CARD_TEXT.replace("- calculus\n", "- calculus\n- synchronisation\n")));
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect(text(toast())).toBe("“synchronisation” is now under Use freely");
  });

  it("changes no card on Undo when the card changed since the press and used the term freely when it was read", async () => {
    then({ parts: [part("mine", { basis: { ...HELD, free: ["synchronisation"] } })] });
    await opened();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    vi.mocked(getCard).mockResolvedValue(shownCard("mine", "changed", "9"));
    await click(button(toast()!, "Undo"));
    expect(text(alert())).toBe("The card already used “synchronisation” freely when the draft was read, so its line stays. Move the term on the card itself, under Profiles.");
    expect(saveCard).not.toHaveBeenCalled();
  });

  it("offers no Undo for a term a sample already uses freely", async () => {
    vi.mocked(getReading).mockResolvedValue(readAs("ece", { settled: { aaaa: "known" } }));
    await opened();
    await chip("settled", "Reader");
    expect(buttons(card("aaaa")).slice(1)).toEqual([]);
    expect(buttons(await openCard("aaaa")).slice(1)).toEqual([]);
  });

  it("asks the list of cards again when it could not be read before", async () => {
    vi.mocked(listCards).mockRejectedValueOnce(refused("no"));
    vi.mocked(getReading).mockResolvedValue(readAs("ece"));
    await opened();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect(dialog()).not.toBeNull();
    expect(markKnown).not.toHaveBeenCalled();
  });
});
