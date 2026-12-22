import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import type { VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { acceptSources, unacceptSources } from "@/api/sources";
import { getVerbatimCards, refileVerbatim } from "@/api/verbatim";
import { HELD } from "@/cards/verbatim/runs";
import { CHANGED } from "@/cards/verbatim/shared";
import { useConsoleStore } from "@/stores/console";

import { settle } from "./landing-dom";
import { DRAFT, SAVED } from "./sources-data";
import { button, chip, click, deferred, opened, tearDown, text } from "./sources-dom";
import { accepted, by, CARDS, verbatim } from "./verbatim-data";
import { alert, BUSY, card, fold, GONE, OFFLINE, openCard, report, save, setUpVerbatim, shownIds, toast } from "./verbatim-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

const always = (fields: Partial<VerbatimCardsPayload> = {}) => vi.mocked(getVerbatimCards).mockImplementation(async () => verbatim(fields));
const refused = (reason: "usage" | "writer_busy", message: string) => new client.Refusal(reason, "", { reason, message, exit_code: 2 });
const accept = async (id: string) => click(button(await openCard(id), "Accept"));
const fake = () => vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
async function run(): Promise<void> {
  await click(button(await report(), "Run verbatim…"));
  await click(document.querySelector<HTMLElement>("[data-run-verbatim-go]")!);
}

describe("accepting a passage", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  it("accepts every id of the card with no re-file, says so, and Undo takes back only what it recorded", async () => {
    always({ cards: by("copied", { agenda_ids: ["a1", "a2"], accepted_ids: ["a2"] }) });
    await opened();
    always({ cards: by("copied", { state: "accepted", agenda_ids: ["a1", "a2"], accepted_ids: ["a1", "a2"] }) });
    await accept("copied");
    expect(refileVerbatim).not.toHaveBeenCalled();
    expect(acceptSources).toHaveBeenCalledWith(DRAFT, ["a1", "a2"]);
    expect(text(toast())).toBe("Accepted the passage at line 7 · Undo");
    expect(toast()!.getAttribute("role")).toBe("status");
    expect(shownIds()).not.toContain("copied");
    always();
    await click(button(toast()!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledWith(DRAFT, ["a1"]);
    expect(toast()).toBeNull();
    expect(shownIds()).toContain("copied");
  });

  it("lets the message go after a few seconds, a later one replacing it, and un-accepts from the row and closed", async () => {
    fake();
    always({ cards: accepted("near") });
    await opened();
    await accept("copied");
    await accept("copied");
    await vi.advanceTimersByTimeAsync(5000);
    await settle();
    expect(toast()).toBeNull();
    await chip("accepted", "Verbatim");
    await click(button(await openCard("near"), "Unaccept"));
    expect(unacceptSources).toHaveBeenLastCalledWith(DRAFT, ["a-near"]);
    await click(button(await fold("near"), "Unaccept"));
    expect(unacceptSources).toHaveBeenCalledTimes(2);
  });

  it("updates both of two passages that share one id", async () => {
    const twin = { ...CARDS[0]!, line: 12, span: CARDS[2]!.span };
    always({ cards: [CARDS[0]!, twin] });
    await opened();
    expect(shownIds()).toEqual(["copied", "copied"]);
    always({ cards: [CARDS[0]!, twin].map((one) => ({ ...one, state: "accepted" as const, accepted_ids: one.agenda_ids })) });
    await accept("copied");
    expect(acceptSources).toHaveBeenCalledTimes(1);
    expect(shownIds()).toEqual([]);
  });

  it("re-files first where the filed report lacks an id, then accepts the ids now on that card", async () => {
    always({ cards: by("bare", { needs_refile: true }) });
    await opened();
    const pending = deferred();
    vi.mocked(refileVerbatim).mockReturnValueOnce(pending.promise);
    always({ cards: by("bare", { agenda_ids: ["fresh"] }) });
    await accept("bare");
    expect(refileVerbatim).toHaveBeenCalledWith(DRAFT);
    expect(acceptSources).not.toHaveBeenCalled();
    expect(button(card("bare"), "Accepting…").disabled).toBe(true);
    expect(button(await openCard("copied"), "Accept").disabled).toBe(true);
    pending.done();
    await settle();
    expect(acceptSources).toHaveBeenCalledWith(DRAFT, ["fresh"]);
    expect(text(toast())).toContain("Accepted the passage at line 16");
  });

  it.each([
    ["is gone", CARDS.filter((one) => one.id !== "bare")],
    ["reads otherwise", by("bare", { draft: [{ text: "other", mark: "none" as const }] })],
  ])("accepts nothing when the passage %s after the re-file", async (_, cards) => {
    always({ cards: by("bare", { needs_refile: true }) });
    await opened();
    always({ cards });
    await accept("bare");
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe("The passage changed; nothing was accepted.");
    expect(CHANGED).toBe("The passage changed; nothing was accepted.");
  });

  it("accepts nothing when the cards cannot be read after the re-file, giving the read's reason", async () => {
    always({ cards: by("bare", { needs_refile: true }) });
    await opened();
    vi.mocked(getVerbatimCards).mockRejectedValue(GONE);
    await accept("bare");
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe(OFFLINE);
  });

  it("accepts nothing when a save overtakes the read after the re-file", async () => {
    always({ cards: by("bare", { needs_refile: true }) });
    await opened();
    const late = deferred();
    vi.mocked(getVerbatimCards).mockImplementationOnce(async () => (await late.promise, verbatim()));
    await accept("bare");
    always({ fingerprint: SAVED });
    await save();
    late.done();
    await settle();
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe(CHANGED);
  });

  it("says on the card, open or closed, that a full run holds the report, until that run is over or the draft is saved", async () => {
    always({ cards: by("bare", { needs_refile: true }) });
    await opened();
    vi.mocked(refileVerbatim).mockRejectedValue(BUSY);
    await accept("bare");
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(card("bare").querySelector("[role=alert]"))).toBe("A full verbatim run is in progress; accept again when it ends.");
    expect(HELD).toBe("A full verbatim run is in progress; accept again when it ends.");
    expect(card("copied").querySelector("[role=alert]")).toBeNull();
    expect(text((await fold("bare")).querySelector("[role=alert]"))).toBe(HELD);
    await run();
    expect(card("bare").querySelector("[role=alert]")).toBeNull();
    await accept("bare");
    expect(card("bare").querySelector("[role=alert]")).not.toBeNull();
    await save();
    expect(card("bare").querySelector("[role=alert]")).toBeNull();
  });

  it("gives the reason of a re-file that failed otherwise, and accepts nothing", async () => {
    always({ cards: by("bare", { needs_refile: true }) });
    await opened();
    vi.mocked(refileVerbatim).mockRejectedValueOnce(refused("writer_busy", "Another command is writing this report."));
    await accept("bare");
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe("Another command is writing this report.");
  });

  it("says the passage changed when the core does not know an id, and reads the cards again", async () => {
    await opened();
    vi.mocked(acceptSources).mockRejectedValueOnce(refused("usage", "NotAcceptable: unknown id"));
    await accept("copied");
    expect(text(alert())).toBe(CHANGED);
    expect(getVerbatimCards).toHaveBeenCalledTimes(2);
    expect(useConsoleStore().last!.title).toContain("review agenda");
  });

  it("gives the core's own reason for any other refusal, and reads nothing again", async () => {
    always({ cards: accepted("near") });
    await opened();
    vi.mocked(acceptSources).mockRejectedValueOnce(refused("writer_busy", "Another command is writing this draft's record."));
    await accept("copied");
    expect(text(alert())).toBe("Another command is writing this draft's record.");
    vi.mocked(unacceptSources).mockRejectedValueOnce(GONE);
    await chip("accepted", "Verbatim");
    await click(button(await openCard("near"), "Unaccept"));
    expect(text(alert())).toBe(OFFLINE);
    expect(getVerbatimCards).toHaveBeenCalledTimes(1);
  });
});
