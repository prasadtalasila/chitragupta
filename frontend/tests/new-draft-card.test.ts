import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { useProfileStore } from "@/stores/profile";

import { answer } from "./corpus-data";
import { unmountAll } from "./helpers";
import { button, choose, settle, stubLanding, text } from "./landing-dom";
import { advanced, create, dialog, field, INIT, reasons, say, sentTo, watching } from "./new-draft-dom";
import { CARD_ROWS, cardList } from "./reader-data";
import { change } from "./reader-dom";

beforeEach(() => {
  watching(stubLanding());
});
afterEach(unmountAll);

const STEP = "2 Reader & scope";
const WHO = "Who is the reader?";
const WITH = "The agent writes for this reader: it uses the terms they know and explains the others.";
const WITHOUT = "With no card, the agent writes for the reader you describe below.";
const cards = { cards: cardList(CARD_ROWS) };

const list = () => document.querySelector<HTMLSelectElement>("[data-new-draft-card]")!;
const options = () => [...list().options].map((one) => [one.text.trim(), one.disabled]);
const hintOf = (box: HTMLElement) => document.getElementById(box.getAttribute("aria-describedby")!)!.textContent;
const labels = () => [...document.querySelectorAll<HTMLElement>('[role="dialog"] form label')].filter((found) => !found.closest('[style*="display: none"]')).map((found) => found.childNodes[0]!.textContent!.trim());

describe("the reader of a new draft, Simple", () => {
  it("is asked for in the author's own words, between the topic and the file, with no card list", async () => {
    const { fetcher } = await dialog(cards);
    expect(labels().slice(0, 4)).toEqual(["Title", "What is it about?", WHO, "File"]);
    const box = field(WHO) as HTMLTextAreaElement;
    expect([box.tagName, box.rows]).toEqual(["TEXTAREA", 3]);
    expect(hintOf(box)).toBe("In your own words: what they know, and what they want. Advanced also offers reader cards.");
    expect(list()).toBeNull();
    expect(fetcher.mock.calls.some(([path]) => path.startsWith("/api/profile"))).toBe(false);
  });

  it("is sent alone of the scope, and a card picked in Advanced is not", async () => {
    const { fetcher } = await dialog(cards);
    await say("Title", "Twin");
    await advanced(STEP);
    await change(list(), "mine");
    await choose("Simple");
    await say(WHO, "Technicians");
    await create();
    expect(sentTo(fetcher, INIT)[0]).toEqual({ draft: "content/drafts/twin.md", genre: "survey", title: "Twin", scope: { reader: "Technicians" }, expect: "e".repeat(64) });
  });

  it("holds Create for a heading line", async () => {
    await dialog(cards);
    await say("Title", "Twin");
    await say(WHO, "# Technicians");
    expect(reasons()).toEqual(['"Who is the reader?" cannot hold a heading line or an HTML comment']);
    expect(button("Create draft").disabled).toBe(true);
  });
});

describe("the reader of a new draft, Advanced", () => {
  it("begins with the card, the author's own before the samples and none chosen", async () => {
    await dialog(cards);
    await advanced(STEP);
    expect(labels().slice(0, 4)).toEqual(["Reader card", WHO, "Covers", "Does not cover"]);
    expect(options()).toEqual([["No card", false], ["ECE + ME (yours)", false], ["Broken (has problems)", true], ["ECE (sample)", false]]);
    expect(list().selectedOptions[0]!.text.trim()).toBe("No card");
    expect(hintOf(list())).toBe(WITHOUT);
    await change(list(), "ece");
    expect(hintOf(list())).toBe(WITH);
  });

  it("keeps the card across the steps and the modes, and sends it with the text", async () => {
    const { fetcher } = await dialog(cards);
    await say("Title", "Twin");
    await say(WHO, "Technicians");
    await advanced(STEP);
    expect(field(WHO).value).toBe("Technicians");
    expect((field(WHO) as HTMLTextAreaElement).rows).toBe(3);
    expect(document.querySelectorAll('[role="dialog"] textarea[data-reader-words]')).toHaveLength(1);
    await change(list(), "mine");
    for (const next of ["4 Outline", STEP, "Simple", "Advanced"]) await choose(next);
    expect(list().value).toBe("mine");
    await choose("4 Outline");
    await create();
    expect(sentTo(fetcher, INIT)[0]).toMatchObject({ scope: { card: "mine", reader: "Technicians" } });
  });

  it("sends no card once No card is chosen again", async () => {
    const { fetcher } = await dialog(cards);
    await say("Title", "Twin");
    await advanced(STEP);
    for (const name of ["mine", ""]) await change(list(), name);
    expect(hintOf(list())).toBe(WITHOUT);
    await choose("4 Outline");
    await create();
    expect(sentTo(fetcher, INIT)[0]).not.toHaveProperty("scope");
  });

  it("says why there are no cards, and still makes the draft", async () => {
    const { fetcher } = await dialog({ cards: 500 });
    await say("Title", "Twin");
    await advanced(STEP);
    expect(options()).toEqual([["No card", false]]);
    expect(document.querySelector("[data-card-problem]")!.textContent).not.toBe("");
    await choose("4 Outline");
    await create();
    expect(sentTo(fetcher, INIT)).toHaveLength(1);
  });

  it("names a picked card that is gone, waits for another in Advanced alone, and lets one be picked", async () => {
    const { fetcher } = await dialog(cards);
    await say("Title", "Twin");
    await advanced(STEP);
    await change(list(), "mine");
    await choose("Simple");
    const before = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(((path: string) => (path === "/api/profile/card/list" ? answer(cardList(CARD_ROWS.slice(0, 1))) : before(path))) as typeof before);
    await choose("Advanced");
    await settle();
    expect(options()).toEqual([["No card", false], ["mine (cannot be used)", true], ["ECE (sample)", false]]);
    expect(list().value).toBe("mine");
    expect(text()).not.toContain(WITH);
    expect(reasons()).toEqual(["Reader card cannot be used: choose another, or No card"]);
    expect(button("Next").disabled).toBe(true);
    await choose("Simple");
    expect([reasons(), button("Create draft").disabled]).toEqual([[], false]);
    await choose("Advanced");
    await change(list(), "ece");
    expect(options()).toHaveLength(2);
    expect([reasons(), button("Next").disabled]).toEqual([[], false]);
  });

  it("does not wait for a card when the cards could not be read again", async () => {
    const { fetcher } = await dialog(cards);
    await say("Title", "Twin");
    await advanced(STEP);
    await change(list(), "mine");
    await choose("Simple");
    useProfileStore().cards = [];
    const before = fetcher.getMockImplementation()!;
    fetcher.mockImplementation(((path: string) => (path === "/api/profile/card/list" ? answer({}, 500) : before(path))) as typeof before);
    await choose("Advanced");
    await settle();
    expect(document.querySelector("[data-card-problem]")).not.toBeNull();
    expect([reasons(), button("Next").disabled]).toEqual([[], false]);
  });
});
