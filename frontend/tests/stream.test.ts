import { afterEach, describe, expect, it, vi } from "vitest";

import { attach, attachLater, detach, pump, type StreamControl, wasHeld } from "@/lib/stream";

function control(): StreamControl {
  return { controller: null, timer: null, attempt: 0 };
}

afterEach(() => vi.useRealTimers());

describe("a held stream", () => {
  it("aborts the stream and drops the timer it had before it opens another", async () => {
    vi.useFakeTimers();
    const held = control();
    const before = new AbortController();
    const again = vi.fn();
    held.controller = before;
    held.timer = setTimeout(() => again(), 10);
    const read = vi.fn();
    const pumped = vi.fn().mockResolvedValue(undefined);
    const lost = vi.fn();
    const open = vi.fn(async (signal: AbortSignal) => {
      expect(before.signal.aborted).toBe(true);
      expect(signal).toBe(held.controller!.signal);
      return read;
    });
    await attach(held, open, pumped, lost);
    await vi.advanceTimersByTimeAsync(20);
    expect(again).not.toHaveBeenCalled();
    expect(pumped).toHaveBeenCalledWith(read, held.controller);
    expect(lost).not.toHaveBeenCalled();
  });

  it("does not wait for the stream to be read to its end", async () => {
    await expect(attach(control(), async () => vi.fn(), () => new Promise(() => undefined), vi.fn())).resolves.toBeUndefined();
  });

  it("is lost with the error that kept it from opening", async () => {
    const held = control();
    const lost = vi.fn();
    const pumped = vi.fn();
    const error = new TypeError("network");
    await attach(held, () => Promise.reject(error), pumped, lost);
    expect(lost).toHaveBeenCalledWith(held.controller, error);
    expect(pumped).not.toHaveBeenCalled();
  });

  it.each([
    ["with its error when it broke", new TypeError("network")],
    ["with none when it ended", null],
  ])("is lost once, %s, after what it said", async (_, error) => {
    const said: unknown[] = [];
    await pump<string>(
      async (receive) => {
        receive("one");
        if (error) throw error;
      },
      (message) => said.push(message),
      (reason) => said.push(reason),
    );
    expect(said).toEqual(["one", error]);
  });

  it("is let go when it ends, and one it replaced changes nothing", () => {
    const held = control();
    const now = new AbortController();
    held.controller = now;
    expect(wasHeld(held, new AbortController())).toBe(false);
    expect(held.controller).toBe(now);
    expect(wasHeld(held, now)).toBe(true);
    expect(held.controller).toBeNull();
    expect(wasHeld(held, now)).toBe(false);
  });

  it("is attached again after the delay of its attempt, each one counted", async () => {
    vi.useFakeTimers();
    const held = control();
    const again = vi.fn();
    for (const attempt of [0, 1, 2]) {
      attachLater(held, (at) => (at + 1) * 100, again);
      expect(held.attempt).toBe(attempt + 1);
      await vi.advanceTimersByTimeAsync((attempt + 1) * 100 - 1);
      expect(again).toHaveBeenCalledTimes(attempt);
      await vi.advanceTimersByTimeAsync(1);
      expect(again).toHaveBeenCalledTimes(attempt + 1);
    }
    attachLater(held, () => 100, again);
    detach(held);
    expect(held.timer).toBeNull();
    await vi.advanceTimersByTimeAsync(200);
    expect(again).toHaveBeenCalledTimes(3);
  });
});
