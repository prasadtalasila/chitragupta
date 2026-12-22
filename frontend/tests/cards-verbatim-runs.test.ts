import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import type { VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { getVerbatimCards, runVerbatim } from "@/api/verbatim";
import { POLL, TRIES } from "@/cards/sources/runs";
import { WAITED } from "@/cards/verbatim/runs";

import { settle } from "./landing-dom";
import { DRAFT, OPENED, SAVED } from "./sources-data";
import { button, click, deferred, disk, opened, reopened, tearDown, text, view } from "./sources-dom";
import { CARDS, restatements, TEXT, verbatim } from "./verbatim-data";
import { alert, BUSY, card, dot, GONE, OFFLINE, report, save, setUpVerbatim, shownIds, status } from "./verbatim-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

const answers = (...payloads: Partial<VerbatimCardsPayload>[]) => payloads.forEach((fields) => vi.mocked(getVerbatimCards).mockResolvedValueOnce(verbatim(fields)));
const always = (fields: Partial<VerbatimCardsPayload> = {}) => vi.mocked(getVerbatimCards).mockImplementation(async () => verbatim(fields));
const polled = async (times = 1) => {
  for (let polls = 0; polls < times; polls++) {
    await vi.advanceTimersByTimeAsync(POLL);
    await settle();
  }
};
const dialog = () => document.querySelector<HTMLElement>("[data-run-verbatim]");
const ask = async () => click(button(await report(), "Run verbatim…"));
const go = () => click(document.querySelector<HTMLElement>("[data-run-verbatim-go]")!);
const run = () => ask().then(go);

describe("the cards after a save, and changes made elsewhere", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  it("asks for the saved text's cards once the read before the save has answered, and shows nothing of that answer", async () => {
    const late = deferred();
    vi.mocked(getVerbatimCards).mockImplementationOnce(async () => (await late.promise, verbatim({ cards: [] })));
    await opened();
    always({ fingerprint: SAVED });
    await save();
    expect(getVerbatimCards).toHaveBeenCalledTimes(1);
    expect(status()).toBe("Verbatim checking…");
    late.done();
    await settle();
    expect(getVerbatimCards).toHaveBeenCalledTimes(2);
    expect(shownIds()).toHaveLength(5);
    expect(card("copied").dataset.edited).toBeUndefined();
  });

  it("asks once for two reads that waited on the same one, and passes over its failure", async () => {
    const late = deferred();
    vi.mocked(getVerbatimCards).mockImplementationOnce(async () => (await late.promise, verbatim()));
    await opened();
    always({ fingerprint: SAVED });
    await save();
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await settle();
    late.fail(GONE);
    await settle();
    expect(getVerbatimCards).toHaveBeenCalledTimes(2);
    expect(alert()).toBeNull();
    expect(shownIds()).toHaveLength(5);
  });

  it("asks again while the same read is running, until it holds the saved text's cards", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    view().dispatch({ changes: { from: TEXT.indexOf("exchanges"), insert: "always " } });
    vi.mocked(getVerbatimCards).mockRejectedValueOnce(BUSY).mockRejectedValueOnce(BUSY);
    always({ fingerprint: SAVED, cards: [CARDS[1]!] });
    await save();
    expect(card("copied").dataset.edited).toBe("true");
    await polled(2);
    expect(getVerbatimCards).toHaveBeenCalledTimes(4);
    expect(alert()).toBeNull();
    expect(shownIds()).toEqual(["bare"]);
  });

  it("lets one read serve two saves of the same text, and stops asking once a later read replaces it", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    vi.mocked(getVerbatimCards).mockRejectedValue(BUSY);
    await save();
    await save();
    expect(getVerbatimCards).toHaveBeenCalledTimes(2);
    always({ fingerprint: SAVED });
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await settle();
    expect(getVerbatimCards).toHaveBeenCalledTimes(3);
    await polled(3);
    expect(getVerbatimCards).toHaveBeenCalledTimes(3);
  });

  it("shows no card from the older text once it stops asking, or the read fails", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    vi.mocked(getVerbatimCards).mockRejectedValue(BUSY);
    await save();
    await vi.advanceTimersByTimeAsync(POLL * (TRIES + 1));
    await settle();
    expect(getVerbatimCards).toHaveBeenCalledTimes(TRIES + 2);
    expect(text(alert())).toBe(WAITED);
    expect(shownIds()).toEqual([]);
    always({ fingerprint: SAVED });
    await save();
    expect(shownIds()).toHaveLength(5);
    expect(alert()).toBeNull();
  });

  it("keeps the cards of the text it shows when a later read of it fails", async () => {
    await opened();
    vi.mocked(getVerbatimCards).mockRejectedValue(GONE);
    Object.assign(disk, { modified: "2026-12-16T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await settle();
    await settle();
    expect(text(alert())).toBe(OFFLINE);
    expect(shownIds()).toHaveLength(5);
  });

  it("shares one set of cards between an editor closed and opened again, read again for newer text", async () => {
    const { pinia, router, wrapper } = await opened();
    const again = await reopened(pinia, router);
    expect(getVerbatimCards).toHaveBeenCalledTimes(1);
    again.unmount();
    disk.expect = SAVED;
    const third = await reopened(pinia, router);
    expect(getVerbatimCards).toHaveBeenCalledTimes(2);
    third.unmount();
    disk.expect = OPENED;
    wrapper.unmount();
  });
});

describe("the full verbatim run", () => {
  beforeEach(setUpVerbatim);
  afterEach(tearDown);

  it("asks first, quoting the last run's time, posts the filed formats, and reads the cards when it ends", async () => {
    await opened();
    await ask();
    expect(text(dialog())).toContain("The last run on this draft took 1 min 41 s; expect about the same.");
    expect(text(dialog())).toContain("It runs in the background. You can keep editing; cards update when it finishes.");
    const pending = deferred();
    vi.mocked(runVerbatim).mockReturnValueOnce(pending.promise);
    await go();
    expect(dialog()).toBeNull();
    expect(runVerbatim).toHaveBeenCalledWith(DRAFT, ["md", "tex"]);
    expect([status(), dot()]).toEqual(["Verbatim running…", "busy"]);
    const said = await report();
    expect(text(said)).toContain("the full run is going in the background…");
    expect(button(said, "Run verbatim…")).toBeUndefined();
    pending.done();
    await settle();
    expect(getVerbatimCards).toHaveBeenCalledTimes(2);
    expect(status()).toBe("Verbatim 2 d");
  });

  it("says several minutes with no run timed, and Cancel runs nothing and gives focus back", async () => {
    always({ restatements: restatements({ run_at: null, seconds: null }) });
    await opened();
    await ask();
    expect(text(dialog())).toContain("It can take several minutes.");
    await click(button(dialog()!, "Cancel"));
    expect(dialog()).toBeNull();
    expect(document.activeElement).toBe(document.querySelector("[data-cards-filters-toggle]"));
    expect(runVerbatim).not.toHaveBeenCalled();
  });

  it("shows a run an earlier page started as running, sends none, and reads the cards once more after it", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    answers({ scan_running: true, cards: [] });
    vi.mocked(getVerbatimCards).mockRejectedValueOnce(BUSY);
    answers({ scan_running: true }, { cards: [] });
    await opened();
    expect(status()).toBe("Verbatim running…");
    expect(button(await report(), "Run verbatim…")).toBeUndefined();
    await polled(3);
    expect(runVerbatim).not.toHaveBeenCalled();
    expect(getVerbatimCards).toHaveBeenCalledTimes(5);
    expect(shownIds()).toHaveLength(5);
    expect(status()).toBe("Verbatim 2 d");
  });

  it("follows one run once, though a save reads the cards while it goes", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    always({ scan_running: true });
    await opened();
    await save();
    vi.mocked(getVerbatimCards).mockClear();
    await polled();
    expect(getVerbatimCards).toHaveBeenCalledTimes(1);
  });

  it("stops following a run that never ends after its last poll", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    always({ scan_running: true });
    await opened();
    await vi.advanceTimersByTimeAsync(POLL * 1200);
    await settle();
    expect(getVerbatimCards).toHaveBeenCalledTimes(1202);
  });

  it("waits out the same run started elsewhere instead of calling it a failure or sending it again", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    vi.mocked(runVerbatim).mockRejectedValueOnce(BUSY);
    answers({ scan_running: true });
    await run();
    await polled(2);
    expect(runVerbatim).toHaveBeenCalledTimes(1);
    expect(alert()).toBeNull();
    expect(status()).toBe("Verbatim 2 d");
  });

  it("takes a newer run time for the run it waited on, though it never saw it going", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    vi.mocked(runVerbatim).mockRejectedValueOnce(BUSY);
    always({ restatements: restatements({ run_at: new Date().toISOString() }) });
    await run();
    await polled();
    expect(runVerbatim).toHaveBeenCalledTimes(1);
    expect(status()).toBe("Verbatim 0 min");
  });

  it("sends the run again when only a re-file was in its way", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    always({ restatements: restatements({ run_at: "2026-12-20T00:00:00Z" }) });
    await opened();
    vi.mocked(runVerbatim).mockRejectedValueOnce(BUSY);
    await run();
    await polled();
    expect(runVerbatim).toHaveBeenCalledTimes(2);
    expect(alert()).toBeNull();
  });

  it("says a run that failed, and one it could not start, and lets the word go at the next run", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    always({ restatements: restatements({ run_at: "2026-12-20T00:00:00Z" }) });
    await opened();
    vi.mocked(runVerbatim).mockRejectedValueOnce(GONE);
    await run();
    expect(text(alert())).toBe(OFFLINE);
    vi.mocked(runVerbatim).mockRejectedValue(BUSY);
    await run();
    expect(alert()).toBeNull();
    await vi.advanceTimersByTimeAsync(POLL * (TRIES + 1));
    await settle();
    expect(text(alert())).toBe(WAITED);
  });

  it("keeps the run going when the editor closes, and shows it running when it opens again", async () => {
    const pending = deferred();
    vi.mocked(runVerbatim).mockReturnValueOnce(pending.promise);
    const { wrapper, pinia, router } = await opened();
    await run();
    wrapper.unmount();
    const again = await reopened(pinia, router);
    expect(status()).toBe("Verbatim running…");
    pending.done();
    await settle();
    expect(status()).toBe("Verbatim 2 d");
    again.unmount();
  });
});
