import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Refusal } from "@/api/client";
import type { DiscoverPayload } from "@/api/generated/corpus/discover";

import { unmountAll } from "./helpers";
import { button, click, popup, prepare, settled, topicsAt } from "./topics-dom";
import { answerFor, FACTORY, topicsServer, TWIN } from "./topics-fixture";

vi.mock("cytoscape", async () => {
  const { FakeCy: Fake } = await import("./topics-fixture");
  return { default: (options: { style: unknown }) => new Fake(options) };
});

beforeEach(prepare);
afterEach(() => unmountAll());

describe("a choice of the Topics views that could not be read", () => {
  it.each([
    [TWIN, `sel=${encodeURIComponent(TWIN)}`, "[data-topic-card]"],
    [FACTORY, `paper=${FACTORY}`, "[data-paper-card]"],
  ])("offers Try again for %s, and shows it once read", async (name, chosen, card) => {
    let end: { done(found: DiscoverPayload): void; fail(error: Error): void } | null = null;
    await topicsAt(`/corpus/topics/table?${chosen}`, 1440, () => {
      const server = topicsServer();
      server.asked.mockImplementation((ask) => (ask.phrase || ask.paper ? new Promise((done, fail) => (end = { done, fail })) : Promise.resolve(answerFor(ask))));
      return server;
    });
    const said = () => popup()!.querySelector('[role="status"]')?.textContent;
    expect([said(), button("Try again", popup()!)]).toEqual([`Reading ${name}…`, undefined]);
    end!.fail(new Refusal("404", "", { reason: "not_found", message: "It is in no topic", exit_code: 1 }));
    await settled();
    expect(said()).toContain("It is in no topic");
    button("Try again", popup()!).focus();
    await click(button("Try again", popup()!));
    expect([said(), popup()!.contains(document.activeElement)]).toEqual([`Reading ${name}…`, true]);
    end!.fail(new Refusal("no answer"));
    await settled();
    expect(said()).toBe("The server is not answering.");
    await click(button("Try again", popup()!));
    end!.done(answerFor(name === TWIN ? { phrase: TWIN } : { paper: FACTORY }));
    await settled();
    expect([said(), popup()!.querySelector(card) !== null]).toEqual([undefined, true]);
  });
});
