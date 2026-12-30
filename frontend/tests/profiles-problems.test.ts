import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { type stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { add, alerts, CARD, cardServer, field, find, listed, markdown, MINE, mode, paused, pressed, profilesAt, save, state, type, words } from "./profiles-dom";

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
    expect(words("[data-card-unchecked]")).toEqual(["The text could not be checked. The server is busy. You can still save it."]);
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
