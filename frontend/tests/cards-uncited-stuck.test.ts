import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { getUncitedCards, refileUncited } from "@/api/uncited";
import { POLL } from "@/cards/runs";

import { settle } from "./landing-dom";
import { SAVED } from "./sources-data";
import { button, click, deferred, opened, tearDown, text } from "./sources-dom";
import { BARE, uncited } from "./uncited-data";
import { alert, card, openCard, setUpUncited } from "./uncited-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/uncited", () => ({ getUncitedCards: vi.fn(), refileUncited: vi.fn(), searchPassages: vi.fn() }));

const save = () => click(document.querySelector<HTMLElement>("[data-editor-save]")!);
const stale = () => uncited({ report: "stale", fingerprint: SAVED });

async function polls(count: number): Promise<void> {
  await vi.advanceTimersByTimeAsync(POLL * count);
  await settle();
}

describe("a save while the page waits out a re-file an earlier page started", () => {
  beforeEach(async () => {
    setUpUncited();
    vi.useFakeTimers({ toFake: ["setTimeout", "clearTimeout"] });
    vi.mocked(getUncitedCards).mockImplementation(async () => uncited({ report: "stale", refile_running: true }));
    await opened();
    await openCard(BARE);
    await save();
    await save();
    await polls(2);
  });
  afterEach(tearDown);

  it("re-files once that one has ended, never beside it, so Accept is offered again", async () => {
    expect(refileUncited).not.toHaveBeenCalled();
    const pending = deferred();
    vi.mocked(refileUncited).mockReturnValueOnce(pending.promise);
    vi.mocked(getUncitedCards).mockImplementation(async () => stale());
    await polls(1);
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(text(button(card(BARE), "re-checking…"))).toBe("re-checking…");
    await polls(3);
    expect(refileUncited).toHaveBeenCalledTimes(1);
    vi.mocked(getUncitedCards).mockImplementation(async () => uncited({ fingerprint: SAVED }));
    pending.done();
    await settle();
    expect(button(card(BARE), "Accept").disabled).toBe(false);
    expect(refileUncited).toHaveBeenCalledTimes(1);
  });

  it("sends that re-file once when it fails, and offers Retry", async () => {
    vi.mocked(refileUncited).mockRejectedValue(new client.Refusal("no answer"));
    vi.mocked(getUncitedCards).mockImplementation(async () => stale());
    await polls(5);
    expect(refileUncited).toHaveBeenCalledTimes(1);
    expect(text(alert())).toBe("The server is not answering.");
    expect(button(card(BARE), "Retry")).toBeDefined();
  });
});
