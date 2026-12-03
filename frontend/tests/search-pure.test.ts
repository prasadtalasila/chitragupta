import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { escapeStep } from "@/keys/escape";
import { cameFrom, leaveSearch } from "@/search/focus";
import { DELAY, type Outcome, schedule } from "@/search/schedule";

interface Held {
  query: string;
  done(value: string): void;
  fail(error: Error): void;
}

function harness() {
  const held: Held[] = [];
  const delivered: [string, Outcome<string>][] = [];
  let current = "";
  const run = vi.fn(
    (query: string) =>
      new Promise<string>((done, fail) => {
        held.push({ query, done, fail });
      }),
  );
  const typed = schedule(run, (query, outcome) => delivered.push([query, outcome]), () => current);
  return {
    held,
    delivered,
    run,
    type(query: string) {
      current = query;
      typed.type(query);
    },
    cancel() {
      current = "";
      typed.cancel();
    },
  };
}

beforeEach(() => vi.useFakeTimers());
afterEach(() => vi.useRealTimers());

describe("schedule", () => {
  it("sends a query 250 ms after the last keystroke, once", async () => {
    const box = harness();
    box.type("s");
    await vi.advanceTimersByTimeAsync(DELAY - 1);
    box.type("sy");
    await vi.advanceTimersByTimeAsync(DELAY - 1);
    expect(box.run).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    expect(box.run.mock.calls).toEqual([["sy"]]);
    expect(DELAY).toBe(250);
  });

  it("keeps one request in flight, and sends only the latest waiting query when it returns", async () => {
    const box = harness();
    box.type("a");
    await vi.advanceTimersByTimeAsync(DELAY);
    box.type("ab");
    await vi.advanceTimersByTimeAsync(DELAY);
    box.type("abc");
    await vi.advanceTimersByTimeAsync(DELAY);
    expect(box.run.mock.calls).toEqual([["a"]]);
    box.held[0]!.done("for a");
    await vi.advanceTimersByTimeAsync(0);
    expect(box.run.mock.calls).toEqual([["a"], ["abc"]]);
    box.held[1]!.done("for abc");
    await vi.advanceTimersByTimeAsync(0);
    expect(box.delivered).toEqual([["abc", { ok: true, value: "for abc" }]]);
  });

  it("does not send again a waiting query the request that just returned answered", async () => {
    const box = harness();
    box.type("ab");
    await vi.advanceTimersByTimeAsync(DELAY);
    box.type("abc");
    await vi.advanceTimersByTimeAsync(DELAY);
    box.type("ab");
    await vi.advanceTimersByTimeAsync(DELAY);
    box.held[0]!.done("for ab");
    await vi.advanceTimersByTimeAsync(0);
    expect(box.run.mock.calls).toEqual([["ab"]]);
    expect(box.delivered).toEqual([["ab", { ok: true, value: "for ab" }]]);
  });

  it("drops a result for a query that is no longer the box's text", async () => {
    const box = harness();
    box.type("a");
    await vi.advanceTimersByTimeAsync(DELAY);
    box.type("ab");
    box.held[0]!.done("for a");
    await vi.advanceTimersByTimeAsync(0);
    expect(box.delivered).toEqual([]);
  });

  it("delivers a failure as one", async () => {
    const box = harness();
    box.type("a");
    await vi.advanceTimersByTimeAsync(DELAY);
    const error = new Error("refused");
    box.held[0]!.fail(error);
    await vi.advanceTimersByTimeAsync(0);
    expect(box.delivered).toEqual([["a", { ok: false, error }]]);
  });

  it("sends nothing more once cancelled, and drops the running request's result", async () => {
    const box = harness();
    box.type("a");
    await vi.advanceTimersByTimeAsync(DELAY);
    box.type("ab");
    await vi.advanceTimersByTimeAsync(DELAY);
    box.type("abc");
    box.cancel();
    box.held[0]!.done("for a");
    await vi.advanceTimersByTimeAsync(DELAY);
    expect(box.run.mock.calls).toEqual([["a"]]);
    expect(box.delivered).toEqual([]);
  });
});

describe("escapeStep", () => {
  const nothing = { dialog: false, inSearch: false, inTextBox: false, searching: false };

  it("leaves Esc to an open dialog or sheet, whatever else holds", () => {
    expect(escapeStep({ dialog: true, inSearch: true, inTextBox: true, searching: true })).toBe("dialog");
  });

  it("clears the search from a search box holding text", () => {
    expect(escapeStep({ ...nothing, inSearch: true, inTextBox: true, searching: true })).toBe("clear");
  });

  it("leaves an empty search box", () => {
    expect(escapeStep({ ...nothing, inSearch: true, inTextBox: true })).toBe("leave-search");
  });

  it("leaves any other text box for its pane, even while a search is active", () => {
    expect(escapeStep({ ...nothing, inTextBox: true, searching: true })).toBe("leave");
  });

  it("clears an active search from outside any text box", () => {
    expect(escapeStep({ ...nothing, searching: true })).toBe("clear");
  });

  it("does nothing otherwise", () => {
    expect(escapeStep(nothing)).toBe("none");
  });
});

describe("leaving the search box", () => {
  afterEach(() => (document.body.innerHTML = ""));

  it("goes back to the element focus came from, or to the step pane when that was inside the search", () => {
    document.body.innerHTML = '<section data-pane="paper" tabindex="-1"></section><section data-pane="agent" tabindex="-1"></section><textarea></textarea><div role="search"><button>Close search</button></div>';
    const prompt = document.querySelector("textarea") as HTMLTextAreaElement;
    cameFrom(prompt);
    leaveSearch("paper");
    expect(document.activeElement).toBe(prompt);
    cameFrom(document.querySelector("button"));
    leaveSearch("agent");
    expect(document.activeElement).toBe(document.querySelector('[data-pane="agent"]'));
  });

  it("goes on to the Paper pane when the step pane cannot take focus, as in a closed drawer", () => {
    document.body.innerHTML = '<section data-pane="corpus"></section><section data-pane="paper" tabindex="-1"></section>';
    cameFrom(null);
    leaveSearch("corpus");
    expect(document.activeElement).toBe(document.querySelector('[data-pane="paper"]'));
  });
});
