import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { acceptSources, unacceptSources } from "@/api/sources";

import { accept, fake, GONE, heldAccept, heldUndo, pass, SOURCES, UNCITED } from "./accepting-dom";
import { settle } from "./landing-dom";
import { DRAFT } from "./sources-data";
import { button, click, deferred, disk, opened, tearDown, text } from "./sources-dom";

vi.mock("@/api/sources", () => ({
  getSources: vi.fn(),
  recheckSources: vi.fn(),
  runSupport: vi.fn(),
  acceptSources: vi.fn(async () => ({ verb: "review agenda" })),
  unacceptSources: vi.fn(async () => ({ verb: "review agenda" })),
}));
vi.mock("@/api/uncited", () => ({ getUncitedCards: vi.fn(), refileUncited: vi.fn(), searchPassages: vi.fn() }));
vi.mock("@/api/verbatim", () => ({ getVerbatimCards: vi.fn(), refileVerbatim: vi.fn(), runVerbatim: vi.fn() }));

describe.each([SOURCES, UNCITED])("the Accepted message of a $type card", (kind) => {
  const message = () => document.querySelector<HTMLElement>(kind.toast);

  beforeEach(kind.setUp);
  afterEach(tearDown);

  it("is the second card's after two accepts in quick succession, for its own whole time", async () => {
    fake();
    await opened();
    await accept(kind.first());
    await pass(4000);
    const write = heldAccept();
    await accept(kind.second());
    expect(text(message())).toContain(kind.says[0]);
    write.done();
    await settle();
    expect(text(message())).toContain(kind.says[1]);
    await pass(4999);
    expect(text(message())).toContain(kind.says[1]);
    await pass(1);
    expect(message()).toBeNull();
  });

  it("is the second card's when the first one's read answers last, and Undo takes back the second", async () => {
    fake();
    await opened();
    const [first, second] = [deferred(), deferred()];
    kind.hold(first.promise);
    await accept(kind.first());
    kind.hold(second.promise);
    await accept(kind.second());
    second.done();
    await settle();
    await pass(3000);
    first.done();
    await settle();
    expect(text(message())).toContain(kind.says[1]);
    await click(button(message()!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledExactlyOnceWith(DRAFT, kind.secondIds);
    expect(message()).toBeNull();
  });

  it("keeps to the first card and its time when a second accept is refused", async () => {
    fake();
    await opened();
    await accept(kind.first());
    await pass(2000);
    vi.mocked(acceptSources).mockRejectedValueOnce(GONE);
    await accept(kind.second());
    expect(text(document.querySelector(kind.alert))).toBe("The server is not answering.");
    expect(text(message())).toContain(kind.says[0]);
    await pass(2999);
    expect(text(message())).toContain(kind.says[0]);
    await pass(1);
    expect(message()).toBeNull();
  });

  it("lets a refusal's words go at the next accept", async () => {
    await opened();
    vi.mocked(acceptSources).mockRejectedValueOnce(GONE);
    await accept(kind.first());
    expect(document.querySelector(kind.alert)).not.toBeNull();
    heldAccept();
    await accept(kind.first());
    expect(document.querySelector(kind.alert)).toBeNull();
  });

  it("offers Undo while the read after the accept runs, which takes the acceptance back for good", async () => {
    fake();
    await opened();
    const read = deferred();
    kind.hold(read.promise);
    await accept(kind.first());
    expect(button(message()!, "Undo").disabled).toBe(false);
    await click(button(message()!, "Undo"));
    expect(unacceptSources).toHaveBeenCalledTimes(1);
    expect(message()).toBeNull();
    read.done();
    await settle();
    expect(message()).toBeNull();
  });

  it("offers no Undo while another write runs, and counts that write's time", async () => {
    fake();
    await opened();
    await accept(kind.first());
    const write = heldAccept(true);
    await accept(kind.second());
    expect(button(message()!, "Undo").disabled).toBe(true);
    await click(button(message()!, "Undo"));
    expect(unacceptSources).not.toHaveBeenCalled();
    await pass(4999);
    expect(button(message()!, "Undo").disabled).toBe(true);
    await pass(1);
    expect(message()).toBeNull();
    write.done();
    await settle();
    expect(message()).toBeNull();
  });

  it("starts its time only at the last read, where another overtook the one after the accept", async () => {
    fake();
    await opened();
    const [first, last] = [deferred(), deferred()];
    kind.hold(first.promise);
    await accept(kind.first());
    kind.hold(last.promise);
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await settle();
    first.done();
    await settle();
    await pass(6000);
    expect(message()).not.toBeNull();
    last.done();
    await settle();
    await pass(4999);
    expect(message()).not.toBeNull();
    await pass(1);
    expect(message()).toBeNull();
  });

  it("is the second card's through a slow read, though the first one's time ends meanwhile", async () => {
    fake();
    await opened();
    await accept(kind.first());
    await pass(4000);
    kind.hold(new Promise(() => undefined));
    await accept(kind.second());
    await pass(3000);
    expect(text(message())).toContain(kind.says[1]);
  });

  it("goes in its own time, though the cards are read again meanwhile", async () => {
    fake();
    await opened();
    await accept(kind.first());
    await pass(3000);
    Object.assign(disk, { modified: "2026-12-15T00:00:00Z" });
    window.dispatchEvent(new Event("focus"));
    await settle();
    await pass(1999);
    expect(message()).not.toBeNull();
    await pass(1);
    expect(message()).toBeNull();
  });

  it("stays while a slow Undo is on its way, and has its whole time once that is refused", async () => {
    fake();
    await opened();
    await accept(kind.first());
    await pass(4000);
    const undo = heldUndo(true);
    await click(button(message()!, "Undo"));
    await pass(3000);
    expect(message()).not.toBeNull();
    undo.done();
    await settle();
    await pass(4999);
    expect(button(message()!, "Undo").disabled).toBe(false);
    await pass(1);
    expect(message()).toBeNull();
  });

  it("has its whole time after a refused Undo, though the read after the accept answered while that ran", async () => {
    fake();
    await opened();
    const read = deferred();
    kind.hold(read.promise);
    await accept(kind.first());
    const undo = heldUndo(true);
    await click(button(message()!, "Undo"));
    read.done();
    await settle();
    await pass(3000);
    undo.done();
    await settle();
    await pass(4999);
    expect(message()).not.toBeNull();
    await pass(1);
    expect(message()).toBeNull();
  });
});
