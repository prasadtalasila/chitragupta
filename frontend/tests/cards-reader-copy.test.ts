import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { askConfirm, postAuthored } from "@/api/authored";
import { getCard, listCards } from "@/api/profile";
import { getReading, markKnown, moveFindings } from "@/api/reader";
import { useConsoleStore } from "@/stores/console";

import { submit, type } from "./profiles-dom";
import { CARD_ROWS, CARD_TEXT, cardRow, FINDINGS, hoursAgo, part, readAs, reading, shownCard, state, TERM, wrote } from "./reader-data";
import { dot, left, NONE_YET, openCard, refused, runs, setUpReader, shownIds, toast } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, click, opened, reopened, tearDown, text } from "./sources-dom";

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

const dialog = () => document.querySelector<HTMLElement>("[data-copy-card]");

describe("Reader knows this on a sample", () => {
  const COPIED = [...CARD_ROWS, cardRow("my-ece", "ECE copy")];
  const moved = (fields = {}) => vi.mocked(getReading).mockResolvedValue(readAs("my-ece", fields));

  beforeEach(() => {
    setUpReader();
    vi.mocked(getReading).mockResolvedValue(readAs("ece"));
    vi.mocked(askConfirm).mockResolvedValue({ expect: "e".repeat(64), blocked: false } as never);
    vi.mocked(postAuthored).mockImplementation(async () => {
      vi.mocked(listCards).mockResolvedValue({ verb: "profile card list", command: "c", version: "1", cards: COPIED, notes: [] });
      return { payload: wrote("profile card copy") } as never;
    });
  });
  afterEach(tearDown);

  async function copies(name = "my-ece"): Promise<void> {
    await click(button(await openCard("aaaa"), "Reader knows this"));
    const box = document.querySelector<HTMLInputElement>("#copy-card-name")!;
    await type(box, name);
    await submit(box);
  }

  it("asks for a copy first, and says what moves and what stays", async () => {
    await opened();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect(text(dialog())).toContain("Copy ECE to edit");
    expect(text(dialog()!.querySelector("[data-copy-why]"))).toBe("ECE is a sample, which cannot be changed. This draft's findings for it move to your copy; those of other drafts stay with the sample.");
    await click(button(dialog()!, "Cancel"));
    expect([dialog(), vi.mocked(moveFindings).mock.calls, vi.mocked(markKnown).mock.calls]).toEqual([null, [], []]);
  });

  it("copies, moves this draft's findings, then marks the term, in that order", async () => {
    await opened();
    vi.mocked(moveFindings).mockImplementation(async () => (moved(), { verb: "review reader" }));
    vi.mocked(markKnown).mockImplementation(async () => (moved({ settled: { aaaa: "known" } }), wrote("profile card knows") as never));
    await copies();
    expect(moveFindings).toHaveBeenCalledWith(DRAFT, "ece", "my-ece");
    expect(markKnown).toHaveBeenCalledWith("my-ece", ["synchronisation"]);
    const order = [postAuthored, moveFindings, markKnown].map((each) => (each as unknown as ReturnType<typeof vi.fn>).mock.invocationCallOrder[0]!);
    expect(order).toEqual([...order].sort((one, other) => one - other));
    expect(new Set(shownIds())).toEqual(new Set(["my-ece:bbbb", "my-ece:cccc"]));
    expect(text(toast())).toBe("“synchronisation” is now under Use freely Undo");
    expect(left()).toBeNull();
    expect(useConsoleStore().entries.map((entry) => entry.failed)).not.toContain(true);
  });

  it("stays on the copy's findings when a sample read later is the newest", async () => {
    await opened();
    vi.mocked(moveFindings).mockImplementation(async () => {
      vi.mocked(getReading).mockResolvedValue(reading({ parts: [part("mine"), part("my-ece")], states: [state("mine"), state("my-ece", { read: null })], findings: [...FINDINGS, ...readAs("my-ece").findings] }));
      return { verb: "review reader" };
    });
    await copies();
    expect(shownIds().every((id) => id!.startsWith("my-ece:"))).toBe(true);
  });

  it("tells the copy from its sample by its name while it keeps the sample's title", async () => {
    COPIED[COPIED.length - 1] = cardRow("my-ece", "ECE");
    await opened();
    vi.mocked(moveFindings).mockImplementation(async () => (moved(), { verb: "review reader" }));
    await copies();
    expect(text(dot())).toBe("Reader: ECE (my-ece), 2 h ago");
    COPIED[COPIED.length - 1] = cardRow("my-ece", "ECE copy");
  });

  it("says what was done when the findings could not be moved, and a second try asks for no other copy", async () => {
    vi.mocked(moveFindings).mockRejectedValueOnce(refused("The acceptance record is unreadable."));
    await opened();
    await copies();
    expect(text(left())).toContain("ECE was copied as my-ece, but this draft's findings were not moved to it: The acceptance record is unreadable.");
    expect(markKnown).not.toHaveBeenCalled();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect(dialog()).toBeNull();
    expect(postAuthored).toHaveBeenCalledTimes(1);
    expect(moveFindings).toHaveBeenCalledTimes(2);
    expect(markKnown).toHaveBeenCalledWith("my-ece", ["synchronisation"]);
    expect(left()).toBeNull();
  });

  it("says what was done when the term could not be marked, and offers that step alone, in a page opened again too", async () => {
    vi.mocked(moveFindings).mockImplementation(async () => (moved(), { verb: "review reader" }));
    vi.mocked(markKnown).mockRejectedValueOnce(refused("The card has problems."));
    const { pinia, router, wrapper } = await opened();
    await copies();
    const says = "ECE was copied as my-ece and this draft's findings moved to it, but “synchronisation” was not marked as known: The card has problems.";
    expect(text(left())).toContain(says);
    wrapper.unmount();
    const again = await reopened(pinia, router);
    expect(text(left())).toContain(says);
    await click(button(left()!, "Mark it as known"));
    expect(moveFindings).toHaveBeenCalledTimes(1);
    expect(markKnown).toHaveBeenCalledTimes(2);
    expect(left()).toBeNull();
    again.unmount();
  });

  it("does not move the findings twice when the first answer was lost", async () => {
    vi.mocked(moveFindings).mockImplementationOnce(async () => {
      moved();
      throw refused("lost");
    });
    await opened();
    await copies();
    expect(button(left()!, "Mark it as known")).toBeDefined();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect(moveFindings).toHaveBeenCalledTimes(1);
    expect(markKnown).toHaveBeenCalledWith("my-ece", ["synchronisation"]);
  });

  it("marks a second term with the first once the copy is there", async () => {
    vi.mocked(getReading).mockResolvedValue(readAs("ece", { findings: [TERM, { ...FINDINGS[1]!, term: "trust" }].map((one) => ({ ...one, card: "ece" })) }));
    vi.mocked(moveFindings).mockRejectedValueOnce(refused("no"));
    await opened();
    await copies();
    await click(button(await openCard("bbbb"), "Reader knows this"));
    expect(markKnown).toHaveBeenCalledWith("my-ece", ["synchronisation", "trust"]);
    expect(text(toast())).toBe("“synchronisation” and “trust” are now under Use freely Undo");
  });

  it("offers no Undo for several terms when the card had one of them under Use freely before", async () => {
    const findings = [TERM, { ...FINDINGS[1]!, term: "trust" }];
    const parts = (card: string) => [part(card, { basis: { text: "t", free: ["trust"], remind: [], explain: ["synchronisation"] } })];
    const as = (card: string) => readAs(card, { findings: findings.map((one) => ({ ...one, card })), parts: parts(card) });
    vi.mocked(getReading).mockResolvedValue(as("ece"));
    vi.mocked(moveFindings).mockRejectedValueOnce(refused("no"));
    await opened();
    await copies();
    vi.mocked(moveFindings).mockImplementation(async () => (vi.mocked(getReading).mockResolvedValue(as("my-ece")), { verb: "review reader" }));
    vi.mocked(getCard).mockResolvedValue(shownCard("my-ece", CARD_TEXT.replace("- calculus\n", "- calculus\n- trust\n")));
    await click(button(await openCard("bbbb"), "Reader knows this"));
    expect(markKnown).toHaveBeenCalledWith("my-ece", ["synchronisation", "trust"]);
    expect(text(toast())).toBe("“synchronisation” and “trust” are now under Use freely");
  });

  it("leaves the copy for a newer reading by another card", async () => {
    await opened();
    vi.mocked(moveFindings).mockImplementation(async () => (moved(), { verb: "review reader" }));
    await copies();
    vi.mocked(getReading).mockResolvedValue(reading({ parts: [part("my-ece"), part("mine")], states: [state("my-ece"), state("mine", { read: hoursAgo(0) })], findings: [...readAs("my-ece").findings, ...FINDINGS] }));
    await runs(`python -m chitragupta.review reader ${DRAFT} --card mine`);
    expect(text(dot())).toBe("Reader: ECE + ME, 0 min ago");
    expect(shownIds().every((id) => id!.startsWith("mine:"))).toBe(true);
  });

  it("waits for the report when the step left is taken before it is read", async () => {
    vi.mocked(moveFindings).mockRejectedValueOnce(refused("no"));
    const { pinia, router, wrapper } = await opened();
    await copies();
    wrapper.unmount();
    moved();
    let answer!: () => void;
    vi.mocked(getReading).mockImplementationOnce(() => new Promise((done) => (answer = () => done(readAs("my-ece")))));
    const again = await reopened(pinia, router);
    await click(button(left()!, "Move the findings"));
    expect(text(document.querySelector("[data-reader-doing]"))).toContain("my-ece");
    answer();
    await vi.waitFor(() => expect(markKnown).toHaveBeenCalled());
    await vi.waitFor(() => expect(toast()).not.toBeNull());
    expect(left()).toBeNull();
    expect([vi.mocked(moveFindings).mock.calls.length, vi.mocked(markKnown).mock.calls]).toEqual([1, [["my-ece", ["synchronisation"]]]]);
    again.unmount();
  });

  it("says why the findings cannot be moved once the report is gone, at each try", async () => {
    vi.mocked(moveFindings).mockImplementation(async () => {
      vi.mocked(getReading).mockRejectedValue(NONE_YET);
      throw NONE_YET;
    });
    await opened();
    await copies();
    for (const tries of [2, 3]) {
      await click(button(left()!, "Move the findings"));
      await vi.waitFor(() => expect(left()).not.toBeNull());
      expect(moveFindings).toHaveBeenCalledTimes(tries);
      expect(text(left())).toContain("were not moved to it: No reader has read this draft yet.");
    }
  });

  it("lets the rest be left, after which the sample asks for a copy again", async () => {
    vi.mocked(moveFindings).mockRejectedValue(refused("no"));
    await opened();
    await copies();
    await click(button(left()!, "Move the findings"));
    expect(moveFindings).toHaveBeenCalledTimes(2);
    await vi.waitFor(() => expect(left()).not.toBeNull());
    await click(button(left()!, "Leave it"));
    expect(left()).toBeNull();
    await click(button(await openCard("aaaa"), "Reader knows this"));
    expect(dialog()).not.toBeNull();
  });
});
