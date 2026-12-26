import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getUncitedCards } from "@/api/uncited";

import { settle } from "./landing-dom";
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
});
