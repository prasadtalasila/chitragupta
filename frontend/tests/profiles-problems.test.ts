import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { type stubResizeObserver, unmountAll } from "./helpers";
import { button, stubLanding } from "./landing-dom";
import { add, alerts, CARD, cardServer, field, find, LIST, listed, markdown, MINE, mode, paused, press, pressed, profilesAt, save, shown, state, type, words } from "./profiles-dom";

let observer: ReturnType<typeof stubResizeObserver>;
let cards: ReturnType<typeof cardServer>;

beforeEach(() => {
  observer = stubLanding();
  cards = cardServer();
});

afterEach(unmountAll);

const PROBLEMS = "/api/profile/card/problems";
const sectionsButton = () => find('[data-card-mode="sections"]');

describe("a card with problems", () => {
  const BAD = `${MINE}stray words\n`;

  it("opens in Markdown with each problem and its line, and says why Sections is off until they are mended", async () => {
    cards.files.mine!.text = BAD;
    await profilesAt(observer, CARD);
    expect(pressed()).toEqual(["markdown"]);
    expect(listed()).toEqual(["Line 13: `stray words` is not a bullet, `- term`"]);
    expect(sectionsButton().getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById(sectionsButton().getAttribute("aria-describedby")!)!.textContent).toBe("Mend these to save the card or to open Sections.");
    await mode("sections");
    expect(pressed()).toEqual(["markdown"]);
    await type(markdown(), MINE);
    await paused();
    expect(listed()).toEqual([]);
    await mode("sections");
    expect(pressed()).toEqual(["sections"]);
  });

  it("stays in Markdown when the text typed last turns out to have one", async () => {
    await profilesAt(observer, CARD);
    await mode("markdown");
    await type(markdown(), BAD);
    await mode("sections");
    expect(pressed()).toEqual(["markdown"]);
    expect(listed()).toHaveLength(1);
  });

  it("goes by the text as it is when the answer comes, not as it was when Sections was pressed", async () => {
    await profilesAt(observer, CARD);
    await mode("markdown");
    await type(markdown(), `${MINE}- fine\n`);
    const late = cards.hold(PROBLEMS);
    await mode("sections");
    await type(markdown(), BAD);
    await late();
    expect(pressed()).toEqual(["markdown"]);
    expect(listed()).toHaveLength(1);
  });

  it("keeps Sections closed when the text cannot be checked, says why, and checks again when asked", async () => {
    await profilesAt(observer, CARD);
    await mode("markdown");
    await type(markdown(), `${MINE}- fine\n`);
    cards.fail[PROBLEMS] = () => cards.refusal("The server is busy.", 503, "refused");
    await mode("sections");
    expect(pressed()).toEqual(["markdown"]);
    expect(sectionsButton().getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById(sectionsButton().getAttribute("aria-describedby")!)!.textContent).toBe("The text could not be checked, so Sections stays closed. The server is busy. You can still save it.");
    await press(button("Check again"));
    expect(find("[data-card-unchecked]")).toBeNull();
    await mode("sections");
    expect(pressed()).toEqual(["sections"]);
  });

  it("says of a sample that could not be checked no word on saving", async () => {
    cards.fail["/api/profile/card/check"] = () => cards.refusal("The server is busy.", 503, "refused");
    await profilesAt(observer, `${LIST}/ece`);
    expect(words("[data-card-unchecked] > span")).toEqual(["The text could not be checked. The server is busy."]);
  });

  it("opens Sections for no other card than the one it was asked for", async () => {
    cards.files.bad = { text: BAD, sample: false };
    const { router } = await profilesAt(observer, CARD);
    await mode("markdown");
    const late = cards.hold("/api/profile/card/check");
    await mode("sections");
    await router.push(`${LIST}/bad`);
    await shown();
    await late();
    expect(pressed()).toEqual(["markdown"]);
  });

  it("checks a card whose file is gone by its text", async () => {
    await profilesAt(observer, CARD);
    await mode("markdown");
    delete cards.files.mine;
    window.dispatchEvent(new Event("focus"));
    await shown();
    await mode("sections");
    expect(pressed()).toEqual(["sections"]);
    expect(cards.bodies(PROBLEMS)).toEqual([{ text: MINE }]);
  });

  it("does not leave Sections for one made there, and says what to mend", async () => {
    await profilesAt(observer, CARD);
    await type(field("Reader"), "");
    await paused();
    expect(pressed()).toEqual(["sections"]);
    expect(words("#card-problems-why")).toEqual(["Mend these to save the card."]);
    expect(listed()).toEqual(["Line 1: the card has no Reader"]);
  });

  it("asks once after a pause in the typing, and drops an answer about an earlier text", async () => {
    await profilesAt(observer, CARD);
    await mode("markdown");
    await type(markdown(), `${MINE}stray a\n`);
    await type(markdown(), BAD);
    expect(cards.bodies(PROBLEMS)).toEqual([]);
    let late = cards.hold(PROBLEMS);
    await paused();
    expect(cards.bodies(PROBLEMS)).toEqual([{ text: BAD }]);
    await type(markdown(), `${MINE}- fine\n`);
    await late();
    expect(listed()).toEqual([]);
    late = cards.hold(PROBLEMS);
    cards.fail[PROBLEMS] = () => cards.refusal("Too late.", 422, "refused");
    await paused();
    await type(markdown(), BAD);
    await late();
    expect(find("[data-card-unchecked]")).toBeNull();
    await paused();
    expect(listed()).toHaveLength(1);
  });

  it("still saves when the check cannot be made, and says so", async () => {
    await profilesAt(observer, CARD);
    cards.fail[PROBLEMS] = () => cards.refusal("The server is busy.", 503, "refused");
    await add("free", "soil");
    await paused();
    expect(words("[data-card-unchecked] > span")).toEqual(["The text could not be checked. The server is busy. You can still save it."]);
    await save();
    expect(cards.files.mine!.text).toContain("- soil\n");
  });

  it("says in the server's words why a save was refused, and keeps the text", async () => {
    await profilesAt(observer, CARD);
    await type(field("Reader"), "");
    await save();
    expect(alerts()).toEqual(["The card `mine` has problems and was not saved."]);
    expect(state()).toBe("Unsaved changes");
    expect(find("[data-moved]")).toBeNull();
  });
});
