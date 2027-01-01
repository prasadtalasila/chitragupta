import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { stubResizeObserver, unmountAll } from "./helpers";
import { settle, stubLanding } from "./landing-dom";
import { CARD_ROWS, cardList } from "./reader-data";
import { stepsAnswer, stepsEntry } from "./steps-data";
import { calls, stepsAt } from "./steps-dom";

let observer: ReturnType<typeof stubResizeObserver>;
beforeEach(() => {
  observer = stubLanding();
});
afterEach(unmountAll);

const line = () => document.querySelector<HTMLAnchorElement>("[data-draft-reader]");

function content(card: string | null, query = "") {
  return stepsAt(observer, 1440, { steps: stepsAnswer(stepsEntry({ card, known_words: 3 })), cards: cardList(CARD_ROWS) }, query);
}

describe("the draft's reader on Content", () => {
  it.each(["", "?mode=edit"])("names the card and opens Scope: %s", async (query) => {
    const { router } = await content("mine", query);
    expect(line()!.textContent!.replace(/\s+/g, " ").trim()).toBe("Reader: ECE + ME ▸ Scope");
    line()!.click();
    await vi.waitFor(() => expect(router.currentRoute.value.query).toEqual({ step: "scope" }));
    expect(router.currentRoute.value.path).toBe("/drafts/dt-overview/survey");
    await settle();
    expect(line()).toBeNull();
  });

  it("is absent with no card, and asks for no cards", async () => {
    const { fetcher } = await content(null);
    expect(line()).toBeNull();
    expect(calls(fetcher, "/api/profile/")).toBe(0);
  });

  it.each(["gone", "broken"])("names a card that cannot be used: %s", async (card) => {
    await content(card);
    expect(line()!.textContent).toContain(`Reader: ${card} (cannot be used)`);
  });
});
