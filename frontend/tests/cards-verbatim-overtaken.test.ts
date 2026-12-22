import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { VerbatimCard, VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { acceptSources, unacceptSources } from "@/api/sources";
import { getVerbatimCards, refileVerbatim, runVerbatim } from "@/api/verbatim";
import { POLL } from "@/cards/sources/runs";
import { useVerbatimRuns } from "@/cards/verbatim/runs";
import { CHANGED } from "@/cards/verbatim/shared";

import { settle } from "./landing-dom";
import { DRAFT, SAVED } from "./sources-data";
import { button, click, deferred, disk, opened, tearDown, text } from "./sources-dom";
import { accepted, by, CARDS, verbatim } from "./verbatim-data";
import { alert, BUSY, card, fold, GONE, OFFLINE, openCard, save, setUpVerbatim, toast } from "./verbatim-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

const RUNNING = "A full verbatim run is in progress; accept again when it ends.";
const ENDED = "Another check of this draft has just ended; accept again.";
const always = (fields: Partial<VerbatimCardsPayload> = {}) => vi.mocked(getVerbatimCards).mockImplementation(async () => verbatim(fields));
const accept = async (id: string) => click(button(await openCard(id), "Accept"));
const said = (id: string) => card(id).querySelector("[role=alert]") && text(card(id).querySelector("[role=alert]"));
const underWay = () => document.querySelector("[data-verbatim-accepting]");
const lacking = () => by("bare", { needs_refile: true });

function heldRead(fields: Partial<VerbatimCardsPayload> = {}) {
  const late = deferred();
  vi.mocked(getVerbatimCards).mockImplementationOnce(async () => (await late.promise, verbatim(fields)));
  return late;
}

async function changedElsewhere(modified = "2026-12-16T00:00:00Z"): Promise<void> {
  Object.assign(disk, { modified });
  window.dispatchEvent(new Event("focus"));
  await settle();
}

describe("an accept whose read is overtaken by a later one", () => {
  beforeEach(async () => {
    setUpVerbatim();
    always({ cards: lacking() });
    await opened();
  });
  afterEach(tearDown);

  async function acceptedAfter(overtaking: () => Promise<unknown>, later: Partial<VerbatimCardsPayload>): Promise<void> {
    const late = heldRead();
    await accept("bare");
    always(later);
    await overtaking();
    late.done();
    await settle();
  }

  it("looks for the passage in the newest read when the re-file is noticed as a change made elsewhere", async () => {
    await acceptedAfter(() => changedElsewhere(), { cards: by("bare", { agenda_ids: ["newest"] }) });
    expect(acceptSources).toHaveBeenCalledExactlyOnceWith(DRAFT, ["newest"]);
    expect(alert()).toBeNull();
    expect(text(toast())).toContain("Accepted the passage at line 16");
  });

  it("accepts the passage where an unrelated save has moved it to", async () => {
    await acceptedAfter(save, { fingerprint: SAVED, cards: by("bare", { line: 18, agenda_ids: ["moved"], draft: [{ text: "the sample corpus\ninto three themes", mark: "none" }] }) });
    expect(acceptSources).toHaveBeenCalledExactlyOnceWith(DRAFT, ["moved"]);
    expect(text(toast())).toContain("Accepted the passage at line 18");
  });

  it("accepts either of two that moved when one acceptance covers both, and neither when it would not", async () => {
    const twins = (second: string): VerbatimCard[] => [17, 19].map((line) => ({ ...CARDS[1]!, line, agenda_ids: [line === 17 ? "one" : second] }));
    await acceptedAfter(save, { fingerprint: SAVED, cards: twins("two") });
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe(CHANGED);
    always({ fingerprint: SAVED, cards: lacking() });
    await save();
    await changedElsewhere("2026-12-17T00:00:00Z");
    await acceptedAfter(() => changedElsewhere("2026-12-18T00:00:00Z"), { fingerprint: SAVED, cards: twins("one") });
    expect(acceptSources).toHaveBeenCalledExactlyOnceWith(DRAFT, ["one"]);
  });

  it("accepts nothing, and says the passage changed, when the save changed its words", async () => {
    await acceptedAfter(save, { fingerprint: SAVED, cards: by("bare", { draft: [{ text: "four themes", mark: "none" }] }) });
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe(CHANGED);
  });

  it("gives the newest read's own problem when that one fails", async () => {
    const late = heldRead();
    await accept("bare");
    vi.mocked(getVerbatimCards).mockRejectedValue(GONE);
    await changedElsewhere();
    late.done();
    await settle();
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe(OFFLINE);
  });

  it("gives up after ten reads, saying the cards are still being read, not that the passage changed", async () => {
    let late = heldRead();
    await accept("bare");
    for (let read = 0; read < 10; read++) {
      const before = late;
      late = heldRead();
      useVerbatimRuns().finished[DRAFT] = read;
      await settle();
      before.done();
      await settle();
    }
    expect(acceptSources).not.toHaveBeenCalled();
    expect(text(alert())).toBe("The cards are still being read; nothing was accepted. Accept again when they settle.");
    late.done();
  });

  it("accepts nothing once the editor has closed", async () => {
    const late = heldRead();
    await accept("bare");
    tearDown();
    late.done();
    await settle();
    expect(acceptSources).not.toHaveBeenCalled();
  });
});

describe("an accept under way, and its Undo", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  it("says it is under way in the panel's messages, the row closed, until the write answers", async () => {
    await opened();
    const pending = deferred();
    vi.mocked(acceptSources).mockImplementationOnce(async () => (await pending.promise, { verb: "review agenda" }));
    await accept("copied");
    await fold("copied");
    expect(underWay()!.getAttribute("role")).toBe("status");
    expect(text(underWay())).toBe("Accepting the passage at line 7…");
    pending.done();
    await settle();
    expect(underWay()).toBeNull();
  });

  it("offers Undo while the closing read runs, which takes the acceptance back", async () => {
    await opened();
    const late = heldRead({ cards: accepted("copied") });
    await accept("copied");
    const undo = button(toast()!, "Undo");
    expect(undo.disabled).toBe(false);
    await click(undo);
    expect(unacceptSources).toHaveBeenCalledWith(DRAFT, ["a-copied"]);
    late.done();
    await settle();
    expect(toast()).toBeNull();
    expect(card("copied").dataset.state).toBe("open");
  });

  it("keeps the message until Undo has been usable for its whole time, another write's not counted", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    await accept("copied");
    await vi.advanceTimersByTimeAsync(3000);
    const pending = deferred();
    vi.mocked(acceptSources).mockImplementationOnce(async () => {
      await pending.promise;
      throw GONE;
    });
    await accept("near");
    await vi.advanceTimersByTimeAsync(20_000);
    await settle();
    expect(button(toast()!, "Undo").disabled).toBe(true);
    pending.done();
    await settle();
    await vi.advanceTimersByTimeAsync(4900);
    await settle();
    expect(button(toast()!, "Undo").disabled).toBe(false);
    await vi.advanceTimersByTimeAsync(200);
    await settle();
    expect(toast()).toBeNull();
  });
});

describe("an accept while another check holds the report", () => {
  beforeEach(async () => {
    setUpVerbatim();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    always({ cards: lacking() });
    await opened();
    vi.mocked(refileVerbatim).mockRejectedValue(BUSY);
  });
  afterEach(tearDown);

  it("says so on the card, open or closed, and follows the run another tab started until it ends", async () => {
    always({ cards: lacking(), scan_running: true });
    await accept("bare");
    expect(acceptSources).not.toHaveBeenCalled();
    expect(said("bare")).toBe(RUNNING);
    expect(said("copied")).toBeNull();
    await fold("bare");
    expect(said("bare")).toBe(RUNNING);
    always({ cards: lacking() });
    await vi.advanceTimersByTimeAsync(POLL);
    await settle();
    expect(said("bare")).toBeNull();
    expect(runVerbatim).not.toHaveBeenCalled();
  });

  it("says that check has ended when the cards show none, until the draft is saved", async () => {
    await accept("bare");
    expect(said("bare")).toBe(ENDED);
    expect(acceptSources).not.toHaveBeenCalled();
    await save();
    expect(said("bare")).toBeNull();
  });

  it("keeps to the read's own problem when the cards cannot be read", async () => {
    vi.mocked(getVerbatimCards).mockRejectedValue(GONE);
    await accept("bare");
    expect(text(alert())).toBe(OFFLINE);
  });

  it("says nothing of an earlier check once the draft was saved while the cards were read", async () => {
    const late = heldRead({ cards: lacking() });
    await accept("bare");
    always({ fingerprint: SAVED, cards: lacking() });
    await save();
    late.done();
    await settle();
    expect(said("bare")).toBeNull();
  });
});
