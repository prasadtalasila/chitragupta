import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getUncitedCards } from "@/api/uncited";
import { useUncitedRuns } from "@/cards/uncited/runs";

import { settle } from "./landing-dom";
import { DRAFT } from "./sources-data";
import { button, click, deferred, opened, tearDown } from "./sources-dom";
import { BARE, by, uncited } from "./uncited-data";
import { openCard, setUpUncited, shownIds } from "./uncited-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/uncited", () => ({ getUncitedCards: vi.fn(), refileUncited: vi.fn(), searchPassages: vi.fn() }));

const toast = () => document.querySelector("[data-uncited-toast]");

describe("the Uncited card's Undo", () => {
  beforeEach(setUpUncited);
  afterEach(tearDown);

  it("keeps the Accepted message its full time after a slow read has taken the card away", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    const read = deferred();
    vi.mocked(getUncitedCards).mockImplementation(async () => {
      await read.promise;
      return uncited({ cards: by(BARE, { state: "accepted" }) });
    });
    await click(button(await openCard(BARE), "Accept"));
    vi.advanceTimersByTime(6000);
    await settle();
    expect(toast()).not.toBeNull();
    read.done();
    await settle();
    expect(shownIds()).toEqual([]);
    vi.advanceTimersByTime(4999);
    await settle();
    expect(toast()).not.toBeNull();
    vi.advanceTimersByTime(1);
    await settle();
    expect(toast()).toBeNull();
  });

  it("starts that time only at the last read, where another overtook the one after the accept", async () => {
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    await opened();
    const [first, last] = [deferred(), deferred()];
    const reads = [first, last];
    vi.mocked(getUncitedCards).mockImplementation(async () => {
      await reads.shift()!.promise;
      return uncited({ cards: by(BARE, { state: "accepted" }) });
    });
    await click(button(await openCard(BARE), "Accept"));
    useUncitedRuns().finished[DRAFT] = 1;
    await settle();
    expect(reads).toHaveLength(0);
    first.done();
    await settle();
    vi.advanceTimersByTime(6000);
    await settle();
    expect([toast() === null, shownIds()]).toEqual([false, [BARE]]);
    last.done();
    await settle();
    expect([toast() === null, shownIds()]).toEqual([false, []]);
    vi.advanceTimersByTime(5000);
    await settle();
    expect(toast()).toBeNull();
  });
});
