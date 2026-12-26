import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { settle } from "./agent-dom";
import { alertOf, bar, button, deferred, form, open, press, REFUSED, refusal, select, selected, sentTo, setUp, tearDown, text, tick, value, view, world, write } from "./rewrite-dom";

const ASK = "/api/agent/rewrite";
const SAVE = "/api/draft/actions/save";
const FULL = "A project keeps at most 20 saved actions.";
const WORDS = "[data-own-words]";
const NAME = "[data-action-name]";

const send = () => button(form(), "Send to agent");
const escape = async () => {
  form()!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await settle();
  await new Promise((done) => setTimeout(done, 5));
};

beforeEach(setUp);
afterEach(tearDown);

describe("Ask for…", () => {
  it("sends the person's own words, and only when there are some", async () => {
    await open("Ask for…");
    expect(form()!.textContent).toContain("Rewrite 2 selected words");
    expect(send().disabled).toBe(true);
    await write(WORDS, "  ");
    expect(send().disabled).toBe(true);
    await write(WORDS, "Lead with the result.");
    await press(form(), "Send to agent");
    expect(sentTo(ASK)[0]).toMatchObject({ instruction: "Lead with the result." });
    expect(sentTo(ASK)[0]).not.toHaveProperty("action");
    expect([form(), bar()]).toEqual([null, null]);
    expect(document.activeElement).toBe(document.querySelector(".cm-content"));
    expect(sentTo(SAVE)).toEqual([]);
    await select("ends");
    await press(bar(), "Ask for…");
    expect(form()!.textContent).toContain("Rewrite 1 selected word");
    expect(form()!.textContent).not.toContain("words");
    expect(value(WORDS)).toBe("");
  });

  it("saves the action first when asked to, then sends with it", async () => {
    await open("Ask for…");
    await write(WORDS, "Lead with the result.");
    expect(form()!.querySelector(NAME)).toBeNull();
    await tick();
    expect(send().disabled).toBe(true);
    await write(NAME, "  Result first ");
    await press(form(), "Send to agent");
    expect(sentTo(SAVE)).toEqual([{ name: "Result first", instruction: "Lead with the result." }]);
    expect(sentTo(ASK)[0]).toMatchObject({ action: "Result first" });
    expect(world.sent.map((one) => one.path)).toEqual([SAVE, ASK]);
  });

  it("says a name is taken, however it is spelled, and sends nothing", async () => {
    await open("Ask for…", "Numbers first");
    await write(WORDS, "Lead with the result.");
    await tick();
    for (const taken of ["tighten", "GROUND", " add  citation ", " ground  it ", "numbers  First"]) {
      await write(NAME, taken);
      expect(alertOf()).toContain("There is already an action called");
      expect(send().disabled).toBe(true);
    }
    form()!.querySelector("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
    await settle();
    expect(world.sent).toEqual([]);
    await tick();
    expect(send().disabled).toBe(false);
  });

  it("sends nothing when the save is refused, and says why with the words kept", async () => {
    await open("Ask for…");
    await write(WORDS, "Lead with the result.");
    await tick();
    await write(NAME, "Result first");
    world.replies[SAVE] = [() => refusal(FULL)];
    await press(form(), "Send to agent");
    expect(alertOf()).toBe(FULL);
    expect([value(WORDS), value(NAME)]).toEqual(["Lead with the result.", "Result first"]);
    expect(sentTo(ASK)).toEqual([]);
  });

  it("keeps the words when the request is refused, and does not save the action twice", async () => {
    await open("Ask for…");
    await write(WORDS, "Lead with the result.");
    await tick();
    await write(NAME, "Result first");
    world.replies[ASK] = [() => refusal(REFUSED), () => refusal(REFUSED)];
    await press(form(), "Send to agent");
    expect(alertOf()).toBe(REFUSED);
    expect(text(form()!.querySelector("[role=status]"))).toBe("Saved as “Result first”.");
    expect(bar()!.querySelector("[role=alert]")).toBeNull();
    expect([value(WORDS), selected()]).toEqual(["Lead with the result.", "ends here"]);
    await press(form(), "Send to agent");
    await write(WORDS, "Lead with the lag.");
    await press(form(), "Send to agent");
    expect(sentTo(SAVE)).toHaveLength(1);
    expect(sentTo(ASK).map(({ action, instruction }) => action ?? instruction)).toEqual(["Result first", "Result first", "Lead with the lag."]);
  });

  it("keeps words of its own when their request is refused", async () => {
    await open("Ask for…");
    await write(WORDS, "Lead with the result.");
    world.replies[ASK] = [() => refusal(REFUSED)];
    await press(form(), "Send to agent");
    expect([alertOf(), value(WORDS)]).toEqual([REFUSED, "Lead with the result."]);
  });

  it("holds to the server's limits, and sends once however often it is pressed", async () => {
    await open("Ask for…");
    await write(WORDS, "Lead.");
    await tick();
    await write(NAME, "Result first");
    expect(form()!.querySelector<HTMLTextAreaElement>(WORDS)!.maxLength).toBe(500);
    expect(form()!.querySelector<HTMLInputElement>(NAME)!.maxLength).toBe(24);
    const held = deferred();
    world.replies[SAVE] = [held.reply];
    await press(form(), "Send to agent");
    expect(send().disabled).toBe(true);
    form()!.querySelector("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
    held.done(refusal(FULL));
    await settle();
    expect(sentTo(SAVE)).toHaveLength(1);
  });

  it("does not send once the text has changed, and says to save first", async () => {
    await open("Ask for…");
    await write(WORDS, "Lead with the result.");
    view().dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    expect(alertOf()).toBe("Save first: the agent reads the saved file");
    expect(send().disabled).toBe(true);
  });

  it("closes on Escape and on Cancel, back in the editor, with the words and the selection as they were", async () => {
    await open("Ask for…");
    await write(WORDS, "Lead with the result.");
    form()!.querySelector<HTMLElement>(WORDS)!.focus();
    await escape();
    expect(form()).toBeNull();
    expect(document.activeElement).toBe(document.querySelector(".cm-content"));
    expect(selected()).toBe("ends here");
    await press(bar(), "Ask for…");
    expect(value(WORDS)).toBe("Lead with the result.");
    await press(form(), "Cancel");
    expect(form()).toBeNull();
    await press(bar(), "Ask for…");
    await press(bar(), "Ask for…");
    expect(form()).toBeNull();
  });

  it("leaves the focus where the person put it", async () => {
    await open("Ask for…");
    const other = document.body.appendChild(document.createElement("input"));
    other.focus();
    await settle();
    await new Promise((done) => setTimeout(done, 5));
    expect(form()).toBeNull();
    expect(document.activeElement).toBe(other);
  });

  it("stays open while its own buttons in the bar are pressed", async () => {
    await open("Ask for…");
    button(bar(), "Ask for…").dispatchEvent(new PointerEvent("pointerdown", { bubbles: true }));
    await settle();
    expect(form()).not.toBeNull();
    await press(bar(), "Edit actions");
    expect(form()!.textContent).toContain("+ New action");
  });
});
