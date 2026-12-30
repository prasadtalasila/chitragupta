import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useAgentStore } from "@/stores/agent";
import { useShellStore } from "@/stores/shell";

import { type stubResizeObserver, unmountAll } from "./helpers";
import { button, stubLanding } from "./landing-dom";
import { confirm } from "./pages-dom";
import { add, alerts, all, CARD, cardServer, find, LIST, MINE, press, profilesAt, SAVE, shown, state, terms, turnEnds, words } from "./profiles-dom";

let observer: ReturnType<typeof stubResizeObserver>;
let cards: ReturnType<typeof cardServer>;

beforeEach(() => {
  observer = stubLanding();
  cards = cardServer();
});

afterEach(unmountAll);

describe("leaving a card", () => {
  function unload(): boolean {
    const event = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(event);
    return event.defaultPrevented;
  }

  it("asks while words are not saved, and stays where the person says so", async () => {
    const asks = vi.spyOn(window, "confirm").mockReturnValue(false);
    const { router } = await profilesAt(observer, CARD);
    expect(unload()).toBe(false);
    await add("free", "soil");
    expect(unload()).toBe(true);
    await router.push(LIST);
    await shown();
    expect(asks).toHaveBeenCalledWith("Your unsaved changes to this card will be lost. Leave anyway?");
    expect(router.currentRoute.value.path).toBe(CARD);
    expect(terms("free")).toContain("soil");
    asks.mockReturnValue(true);
    await router.push(`${LIST}/ece`);
    await shown();
    expect(unload()).toBe(false);
    await router.push(CARD);
    await shown();
    expect(terms("free")).toEqual(["calculus", "statics"]);
    await add("free", "soil");
    await router.push("/activity");
    await shown();
    expect(unload()).toBe(false);
    asks.mockClear();
    await router.push("/corpus/search");
    expect(asks).not.toHaveBeenCalled();
  });

  it.each([
    ["answers", false],
    ["is refused", true],
  ])("shows the next card as it is on disk when a save of the last one %s late", async (_, refused) => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const { router } = await profilesAt(observer, CARD);
    await add("free", "soil");
    const late = cards.hold(SAVE);
    if (refused) cards.fail[SAVE] = () => cards.refusal("No.", 422, "refused");
    find("[data-card-save]").click();
    await shown();
    await router.push(`${LIST}/ece`);
    await shown();
    await late();
    expect([words("[data-screen-heading]"), alerts(), find("[data-moved]")]).toEqual([["ECE"], [], null]);
  });

  it("shows the card on disk when it was opened again before its save answered", async () => {
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const { router } = await profilesAt(observer, CARD);
    await add("free", "soil");
    const late = cards.hold(SAVE);
    find("[data-card-save]").click();
    await shown();
    await router.push(LIST);
    await router.push(CARD);
    await shown();
    await late();
    expect([terms("free"), state()]).toEqual([["calculus", "statics"], "Saved on disk"]);
  });

  it("shows nothing of a card that was read again just as it was left", async () => {
    const { router } = await profilesAt(observer, CARD);
    const late = cards.hold("/api/profile/card/show");
    await turnEnds();
    await router.push(LIST);
    await late();
    expect(words("[data-screen-heading]")).toEqual(["Reader cards"]);
    expect(all("[data-card-row]")).toHaveLength(2);
  });

  it.each([true, false])("drops what a card said once another is opened, a refusal or not (%s)", async (refused) => {
    const { router } = await profilesAt(observer, CARD);
    const late = cards.hold("/api/profile/card/show");
    if (refused) cards.fail["/api/profile/card/show"] = () => cards.refusal("Too late.", 422, "refused");
    await router.push(`${LIST}/ece`);
    await shown();
    expect(find('[data-pane="view"]').textContent).toContain("Opening the card…");
    await router.push(CARD);
    await shown();
    await late();
    expect(find('[data-pane="view"] [role="alert"]')).toBeNull();
    expect(terms("free")).toEqual(["calculus", "statics"]);
  });
});

describe("Delete…", () => {
  it("asks once, and goes back to the list without a word on what was not saved", async () => {
    const asks = vi.spyOn(window, "confirm");
    const { router } = await profilesAt(observer, CARD);
    await add("free", "soil");
    await press(button("Delete…"));
    expect(words("[data-confirm-write] h2")).toEqual(["Delete the card?"]);
    await press(find("[data-confirm-cancel]"));
    expect([cards.files.mine!.text, terms("free").at(-1)]).toEqual([MINE, "soil"]);
    await press(button("Delete…"));
    await confirm();
    expect(cards.files.mine).toBeUndefined();
    expect(router.currentRoute.value.path).toBe(LIST);
    expect(all("[data-card-row]")).toHaveLength(1);
    expect(asks).not.toHaveBeenCalled();
  });

  it("says why it could not", async () => {
    await profilesAt(observer, CARD);
    cards.fail["/api/profile/card/delete"] = () => cards.refusal("The file is held.", 422, "refused");
    await press(button("Delete…"));
    await confirm();
    expect(alerts()).toEqual(["The file is held."]);
    expect(terms("free")).toEqual(["calculus", "statics"]);
  });
});

describe("Ask agent to revise…", () => {
  it("fills the agent's box with the card and the skill, and sends nothing", async () => {
    await profilesAt(observer, CARD);
    await press(button("Ask agent to revise…"));
    const agent = useAgentStore();
    expect(agent.draftText).toBe("Revise the reader card mine with the reader-card-writer skill.\nFile: content/profiles/readers/cards/mine.md\nWhat to change: ");
    expect([agent.history, useShellStore().said]).toEqual([[], "Request added to the prompt"]);
  });

  it("waits for a save, since the agent reads the file", async () => {
    await profilesAt(observer, CARD);
    await add("free", "soil");
    const asking = button("Ask agent to revise…");
    expect(asking.getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById(asking.getAttribute("aria-describedby")!)!.textContent).toBe("Save first: the agent reads the saved file");
    await press(asking);
    expect(useAgentStore().draftText).toBe("");
  });
});
