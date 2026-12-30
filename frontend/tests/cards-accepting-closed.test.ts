import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import * as client from "@/api/client";
import { acceptSources, getSources, recheckSources } from "@/api/sources";

import { accept, fake, OTHER, SOURCES, UNCITED, VERBATIM } from "./accepting-dom";
import { SYNC } from "./corpus-data";
import { settle } from "./landing-dom";
import { sources } from "./sources-data";
import { button, click, deferred, open, opened, reopened, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/uncited", () => ({ getUncitedCards: vi.fn(), refileUncited: vi.fn(), searchPassages: vi.fn() }));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

function messageTimers(): () => number {
  const [set, cleared] = [vi.spyOn(globalThis, "setTimeout"), vi.spyOn(globalThis, "clearTimeout")];
  return () => {
    const mine = set.mock.results.filter((_, call) => set.mock.calls[call]![1] === 5000).map((one) => one.value as unknown);
    return mine.filter((timer) => !cleared.mock.calls.some(([one]) => one === timer)).length;
  };
}

describe.each([SOURCES, UNCITED])("the read after an accept of a $type card", (kind) => {
  beforeEach(kind.setUp);
  afterEach(tearDown);

  it("starts no timer when the read after the accept answers once the editor has closed", async () => {
    fake();
    const timers = messageTimers();
    const { wrapper } = await opened();
    const read = deferred();
    kind.hold(read.promise);
    await accept(kind.first());
    wrapper.unmount();
    read.done();
    await settle();
    expect(timers()).toBe(0);
  });
});

describe.each([SOURCES, UNCITED, VERBATIM])("the Accepted message of a $type card whose editor closes", (kind) => {
  const message = () => document.querySelector(kind.toast);

  beforeEach(kind.setUp);
  afterEach(tearDown);

  it("leaves no timer behind, and does not come back with the draft", async () => {
    fake();
    const timers = messageTimers();
    const { wrapper, pinia, router } = await opened();
    await accept(kind.first());
    expect(message()).not.toBeNull();
    expect(timers()).toBe(1);
    wrapper.unmount();
    expect(timers()).toBe(0);
    const again = await reopened(pinia, router);
    expect(message()).toBeNull();
    again.unmount();
  });

  it("is not shown for the draft opened next", async () => {
    fake();
    const { wrapper } = await opened();
    await accept(kind.first());
    wrapper.unmount();
    await opened({ draft: OTHER });
    expect(message()).toBeNull();
    await accept(kind.first());
    expect(acceptSources).toHaveBeenLastCalledWith(OTHER, expect.anything());
    expect(message()).not.toBeNull();
  });
});

describe("an accept of a Source card", () => {
  beforeEach(SOURCES.setUp);
  afterEach(tearDown);

  it("starts no re-check when the cards read after it, or after its Undo, find the report stale", async () => {
    await opened();
    vi.mocked(getSources).mockImplementation(async () => sources({ provenance_report: "stale" }));
    await accept(open(SYNC));
    await click(button(document.querySelector("[data-accepted-toast]")!, "Undo"));
    expect(getSources).toHaveBeenCalledTimes(3);
    expect(recheckSources).not.toHaveBeenCalled();
  });

  it("gives the core's own words when the core does not know an id, and reads nothing again", async () => {
    await opened();
    const message = "No agenda item `u-sync` for this draft.";
    vi.mocked(acceptSources).mockRejectedValueOnce(new client.Refusal("usage", "", { reason: "usage", message, exit_code: 2 }));
    await accept(open(SYNC));
    expect(text(document.querySelector(SOURCES.alert))).toBe(message);
    expect(getSources).toHaveBeenCalledTimes(1);
  });
});
