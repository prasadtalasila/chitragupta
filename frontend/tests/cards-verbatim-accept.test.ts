import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import type { VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { acceptSources, unacceptSources } from "@/api/sources";
import { getVerbatimCards, refileVerbatim } from "@/api/verbatim";
import { BEHIND, CHANGED } from "@/cards/verbatim/shared";
import { useConsoleStore } from "@/stores/console";

import { settle } from "./landing-dom";
import { DRAFT } from "./sources-data";
import { button, chip, click, deferred, opened, tearDown, text } from "./sources-dom";
import { accepted, by, CARDS, verbatim } from "./verbatim-data";
import { alert, card, fold, GONE, OFFLINE, openCard, setUpVerbatim, shownIds, toast } from "./verbatim-dom";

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

  it("keeps the message its full time after a slow read has taken the card away", async () => {
    fake();
    always();
    await opened();
    const read = deferred();
    vi.mocked(getVerbatimCards).mockImplementation(async () => {
      await read.promise;
      return verbatim({ cards: by("copied", { state: "accepted" }) });
    });
    await accept("copied");
    await vi.advanceTimersByTimeAsync(6000);
    expect(toast()).not.toBeNull();
    read.done();
    await settle();
    expect(shownIds()).not.toContain("copied");
    await vi.advanceTimersByTimeAsync(4999);
    expect(toast()).not.toBeNull();
    await vi.advanceTimersByTimeAsync(1);
    await settle();
    expect(toast()).toBeNull();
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

  it("re-files first where the filed report lacks an id, then accepts the ids of the card clicked, not one a paper added meanwhile", async () => {
    always({ cards: by("bare", { needs_refile: true }) });
    await opened();
    const pending = deferred();
    vi.mocked(refileVerbatim).mockReturnValueOnce(pending.promise);
    always({ cards: by("bare", { agenda_ids: ["a-bare", "fresh"] }) });
    await accept("bare");
    expect(refileVerbatim).toHaveBeenCalledWith(DRAFT);
    expect(acceptSources).not.toHaveBeenCalled();
    expect(button(card("bare"), "Accepting…").disabled).toBe(true);
    expect(button(await openCard("copied"), "Accept").disabled).toBe(true);
    pending.done();
    await settle();
    expect(acceptSources).toHaveBeenCalledExactlyOnceWith(DRAFT, ["a-bare"]);
    expect(text(toast())).toContain("Accepted the passage at line 16");
    await click(button(toast()!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledExactlyOnceWith(DRAFT, ["a-bare"]);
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

  it("gives the reason of a re-file that failed otherwise, and accepts nothing", async () => {
    always({ cards: by("bare", { needs_refile: true }) });
    await opened();
    vi.mocked(refileVerbatim).mockRejectedValueOnce(refused("writer_busy", "Another command is writing this report."));
    await accept("bare");
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe("Another command is writing this report.");
  });

  const UNKNOWN = "NotAcceptable: unknown id";

  it("reads the cards again when the core does not know an id, and says the passage changed only where they lack it", async () => {
    await opened();
    always({ cards: CARDS.slice(1) });
    vi.mocked(acceptSources).mockRejectedValueOnce(refused("usage", UNKNOWN));
    await accept("copied");
    expect(text(alert())).toBe(CHANGED);
    expect(getVerbatimCards).toHaveBeenCalledTimes(2);
    expect(useConsoleStore().last!.title).toContain("review agenda");
  });

  it("says the filed report is behind when the core does not know an id of a passage still there", async () => {
    await opened();
    vi.mocked(acceptSources).mockRejectedValueOnce(refused("usage", UNKNOWN));
    await accept("copied");
    expect(text(alert())).toBe(BEHIND);
    expect(BEHIND).toBe("The filed report is behind the draft; nothing was accepted. Accept again.");
    vi.mocked(acceptSources).mockRejectedValueOnce(refused("usage", UNKNOWN));
    vi.mocked(getVerbatimCards).mockRejectedValue(GONE);
    await accept("copied");
    expect(text(alert())).toBe(OFFLINE);
  });

  it("gives the core's own reason when it refuses an un-accept, and reads the cards again", async () => {
    always({ cards: accepted("near") });
    await opened();
    await chip("accepted", "Verbatim");
    vi.mocked(unacceptSources).mockRejectedValueOnce(refused("usage", "Not accepted: a-near"));
    await click(button(await openCard("near"), "Unaccept"));
    expect(text(alert())).toBe("Not accepted: a-near");
    expect(getVerbatimCards).toHaveBeenCalledTimes(2);
  });

  it("lets the Accepted message go when its passage is un-accepted from the card, and not for another's", async () => {
    always({ cards: accepted("near") });
    await opened();
    await chip("accepted", "Verbatim");
    always({ cards: accepted("near").map((one) => (one.id === "copied" ? { ...one, state: "accepted" as const, accepted_ids: one.agenda_ids } : one)) });
    await accept("copied");
    await click(button(await openCard("near"), "Unaccept"));
    expect(toast()).not.toBeNull();
    await click(button(await openCard("copied"), "Unaccept"));
    expect(unacceptSources).toHaveBeenLastCalledWith(DRAFT, ["a-copied"]);
    expect(toast()).toBeNull();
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
