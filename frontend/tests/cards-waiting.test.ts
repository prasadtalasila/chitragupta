import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { patiently, POLL, polled, TRIES } from "@/cards/runs";

import { FULL } from "./sources-dom";

const BUSY = new client.Refusal("busy", "", { reason: "busy", message: "Already running.", exit_code: 1 });
const always = () => true;

describe("waiting for a slow command another page runs", () => {
  beforeEach(() => void vi.useFakeTimers());
  afterEach(() => void vi.useRealTimers());

  it("asks no more once the answer is no longer wanted", async () => {
    let wanted = true;
    const ask = vi.fn().mockRejectedValue(BUSY);
    const answer = patiently(ask, () => wanted, "Still running.");
    await vi.advanceTimersByTimeAsync(POLL);
    expect(ask).toHaveBeenCalledTimes(2);
    wanted = false;
    await vi.advanceTimersByTimeAsync(POLL * 3);
    expect(await answer).toBeNull();
    expect(ask).toHaveBeenCalledTimes(2);
  });

  it.each([
    ["the words given, for one still running", BUSY, "Still running."],
    ["the queue's own words, for a full one", FULL, FULL.refusal!.message],
  ])("gives up after its last try with %s", async (_, refusal, message) => {
    const ask = vi.fn().mockRejectedValue(refusal);
    const answer = expect(patiently(ask, always, "Still running.")).rejects.toMatchObject({ refusal: { message } });
    await vi.advanceTimersByTimeAsync(POLL * TRIES);
    await answer;
    expect(ask).toHaveBeenCalledTimes(TRIES + 1);
  });

  it("does not ask again after any other failure", async () => {
    const ask = vi.fn().mockRejectedValue(new client.Refusal("no answer"));
    await expect(patiently(ask, always, "Still running.")).rejects.toMatchObject({ code: "no answer" });
    expect(ask).toHaveBeenCalledTimes(1);
  });

  it("looks for an hour for a run to end, past looks that fail, then gives none", async () => {
    const ask = vi.fn(async () => ({ running: true }));
    ask.mockRejectedValueOnce(new client.Refusal("no answer"));
    const answer = polled(ask, (found) => !found.running);
    await vi.advanceTimersByTimeAsync(60 * 60 * 1000);
    expect(await answer).toBeNull();
    expect(ask).toHaveBeenCalledTimes(1200);
  });
});
