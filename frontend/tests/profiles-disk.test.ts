import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { EVERY } from "@/composables/useLookAgain";

import { answer } from "./corpus-data";
import { type stubResizeObserver, unmountAll } from "./helpers";
import { button, stubLanding } from "./landing-dom";
import { add, alerts, all, CARD, cardServer, field, find, LIST, listed, MINE, press, pressed, profilesAt, save, SAVE, shown, state, terms, turnEnds, words } from "./profiles-dom";

let observer: ReturnType<typeof stubResizeObserver>;
let cards: ReturnType<typeof cardServer>;

beforeEach(() => {
  observer = stubLanding();
  cards = cardServer();
});

afterEach(unmountAll);

const SHOW = "/api/profile/card/show";
const GONE = "The card's file was moved or deleted. Its text is kept here: save it as a new file, or leave it.";

describe("a card changed on disk", () => {
  const THEIRS = MINE.replace("statics", "dynamics").replace("bridges", "tunnels");

  it("sends what the file was when it was opened, and what each save made of it", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    await save();
    await add("free", "rock");
    await save();
    const sent = cards.bodies(SAVE);
    expect(sent.map((body) => body.expect)).toEqual([cards.digest(MINE), cards.digest(sent[0]!.text!)]);
    expect(cards.files.mine!.text).toContain("- soil\n- rock\n");
  });

  async function refused() {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    cards.files.mine!.text = THEIRS;
    await save();
  }

  it("offers both texts when a save finds another", async () => {
    await refused();
    expect(alerts()).toEqual(["The card changed on disk since you opened it, so nothing was saved. Compare the two texts, then choose Discard mine or Keep mine."]);
    await press(button("Compare"));
    expect(find('[aria-label="Yours"]').textContent).toContain("- soil");
    expect(find('[aria-label="On disk"]').textContent).toBe(THEIRS);
    expect(words("[data-moved-texts] figcaption")).toEqual(["Yours", "On disk"]);
    await add("free", "rock");
    expect(find('[aria-label="Yours"]').textContent).toContain("- soil\n- rock");
    await press(button("Discard mine"));
    expect([terms("free"), state(), alerts()]).toEqual([["calculus", "dynamics"], "Saved on disk", []]);
  });

  it("names the Save that failed, and offers no other text for a conflict that is not about the file", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    cards.fail[SAVE] = () => answer({ detail: "boom" }, 500);
    await save();
    expect([alerts(), find("[data-moved]")]).toEqual([["The Save failed (500: boom)."], null]);
    cards.files.mine!.text = THEIRS;
    cards.fail[SAVE] = () => cards.refusal("Another command holds it.", 409, "conflict");
    await save();
    expect([alerts(), find("[data-moved]")]).toEqual([["Another command holds it."], null]);
  });

  it("replaces the one on disk only when asked to twice", async () => {
    await refused();
    await press(button("Keep mine"));
    expect(cards.files.mine!.text).toBe(THEIRS);
    await press(button("Replace it"));
    expect(cards.files.mine!.text).toContain("- soil");
    expect([state(), find("[data-moved]")]).toEqual(["Saved on disk", null]);
  });

  it("shows what an agent wrote, once its turn ends, when the window comes back and every half minute", async () => {
    const timers = vi.spyOn(window, "setInterval");
    await profilesAt(observer, CARD);
    cards.files.mine!.text = THEIRS;
    await turnEnds();
    expect([terms("free"), field("Reader").value, state()]).toEqual([["calculus", "dynamics"], "Builds tunnels.", "Saved on disk"]);
    cards.files.mine!.text = MINE;
    window.dispatchEvent(new Event("focus"));
    await shown();
    expect(terms("free")).toEqual(["calculus", "statics"]);
    cards.files.mine!.text = `${THEIRS}stray\n`;
    for (const [tick] of timers.mock.calls.filter(([, every]) => every === EVERY)) (tick as () => void)();
    await shown();
    expect([pressed(), listed()]).toEqual([["markdown"], ["Line 13: `stray` is not a bullet, `- term`"]]);
  });

  it("never writes over words not saved: both texts are offered", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    cards.files.mine!.text = THEIRS;
    await turnEnds();
    expect(terms("free")).toEqual(["calculus", "statics", "soil"]);
    expect(alerts()).toEqual(["This file changed on disk while you were typing. Your text is kept here, unsaved."]);
    expect(find("[data-moved]")).not.toBeNull();
  });

  it("keeps words typed while a save was answering", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    const answer = cards.hold(SAVE);
    find("[data-card-save]").click();
    await shown();
    expect((find("[data-card-save]") as HTMLButtonElement).disabled).toBe(true);
    await add("free", "rock");
    await answer();
    expect(terms("free")).toEqual(["calculus", "statics", "soil", "rock"]);
    expect([alerts(), cards.files.mine!.text.includes("soil"), cards.files.mine!.text.includes("rock")]).toEqual([[], true, false]);
    expect(state()).toBe("Unsaved changes");
  });

  it("offers to save the text as a new file when the file is gone", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    delete cards.files.mine;
    await save();
    expect(alerts()).toEqual([GONE]);
    expect(find("[data-moved]")).toBeNull();
    await press(button("Save it as a new file"));
    expect(cards.bodies(SAVE).at(-1)!.expect).toBeNull();
    expect(cards.files.mine!.text).toContain("- soil");
    expect(button("Save it as a new file")).toBeUndefined();
  });

  it("says that the file of a card nobody edited is gone, until a look finds it back", async () => {
    await profilesAt(observer, CARD);
    delete cards.files.mine;
    await turnEnds();
    expect([state(), alerts()]).toEqual(["Not on disk", [GONE]]);
    expect(button("Ask agent to revise…").getAttribute("aria-disabled")).toBe("true");
    expect(terms("free")).toEqual(["calculus", "statics"]);
    cards.files.mine = { text: MINE, sample: false };
    await turnEnds();
    expect([state(), alerts(), button("Save it as a new file")]).toEqual(["Saved on disk", [], undefined]);
  });

  it("offers both texts when the file came back as another while words were typed", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    delete cards.files.mine;
    await save();
    cards.files.mine = { text: THEIRS, sample: false };
    await turnEnds();
    expect(button("Save it as a new file")).toBeUndefined();
    expect(find("[data-moved]")).not.toBeNull();
    expect(alerts()).toHaveLength(1);
  });

  it("takes a look that met its own save for no one else's writing", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    const read = cards.hold(SHOW);
    window.dispatchEvent(new Event("focus"));
    await shown();
    const answer = cards.hold(SAVE);
    find("[data-card-save]").click();
    await shown();
    cards.files.mine!.text = MINE.replace("- statics\n", "- statics\n- soil\n");
    await read();
    const reads = cards.asked.filter((one) => one.path === SHOW).length;
    await turnEnds();
    expect(cards.asked.filter((one) => one.path === SHOW)).toHaveLength(reads);
    cards.files.mine!.text = MINE;
    await answer();
    expect([alerts(), state(), all("[data-moved]")]).toEqual([[], "Saved on disk", []]);
  });

  it("offers no choice any more once the words typed were taken back and the file shown", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    cards.files.mine!.text = THEIRS;
    await turnEnds();
    expect(find("[data-moved]")).not.toBeNull();
    await press(button("Remove soil from Use freely"));
    await turnEnds();
    expect([terms("free"), alerts(), all("[data-moved]")]).toEqual([["calculus", "dynamics"], [], []]);
  });

  it("offers nothing when the other text cannot be read", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    cards.files.mine!.text = THEIRS;
    cards.fail["/api/profile/card/show"] = () => cards.refusal("It cannot be read.", 422, "refused");
    await save();
    expect([find("[data-moved]"), button("Save it as a new file")]).toEqual([null, undefined]);
  });

  it("says that there is no such card, and opens it once it has been written", async () => {
    await profilesAt(observer, `${LIST}/later`);
    expect(find('[data-pane="view"] [role="alert"]').textContent).toBe("There is no card named `later`.");
    expect(words("[data-screen-heading]")).toEqual(["later"]);
    cards.files.later = { text: MINE, sample: false };
    await turnEnds();
    expect(terms("free")).toEqual(["calculus", "statics"]);
    expect(find('[data-pane="view"] [role="alert"]')).toBeNull();
  });
});
