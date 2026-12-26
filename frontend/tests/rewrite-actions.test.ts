import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { settle } from "./agent-dom";
import { answer } from "./corpus-data";
import { alertOf, bar, BUILT_IN, button, deferred, form, names, opened, open, press, REFUSED, refusal, select, sentTo, setUp, tearDown, text, tick, TIGHTEN, value, world, write } from "./rewrite-dom";

const ASK = "/api/agent/rewrite";
const SAVE = "/api/draft/actions/save";
const DELETE = "/api/draft/actions/delete";
const LIST = "/api/draft/actions/list";
const WORDS = "[data-own-words]";
const NAME = "[data-action-name]";
const INSTRUCTION = "[data-action-instruction]";

beforeEach(setUp);
afterEach(tearDown);

describe("My actions", () => {
  it("runs a saved one with one click, and opens one to edit", async () => {
    await open("My actions ▾", "Numbers first", "Plain words");
    expect(names(form())).toEqual(["Numbers first Lead with the numbers.", "Edit Numbers first", "Plain words Lead with the numbers.", "Edit Plain words", "Edit actions…"]);
    await press(form(), "Edit Plain words");
    expect(value(NAME)).toBe("Plain words");
    await press(bar(), "My actions ▾");
    await press(form(), "Edit actions…");
    expect(value(NAME)).toBe("Tighten");
    await press(bar(), "My actions ▾");
    await press(form(), "Plain words Lead with the numbers.");
    expect(sentTo(ASK)[0]).toMatchObject({ action: "Plain words" });
    expect(form()).toBeNull();
  });

  it("says in the bar why a saved one was refused", async () => {
    await open("My actions ▾", "Numbers first");
    world.replies[ASK] = [() => refusal(REFUSED)];
    await press(form(), "Numbers first Lead with the numbers.");
    expect(form()).toBeNull();
    expect(text(bar()!.querySelector("[role=alert]"))).toBe(REFUSED);
  });
});

describe("Edit actions", () => {
  const chosen = () => text(form()!.querySelector('[aria-pressed="true"]'));

  it("saves a built-in action's new instruction, and restores it", async () => {
    await open("Edit actions");
    expect([chosen(), value(NAME), value(INSTRUCTION)]).toEqual(["Tighten", "Tighten", TIGHTEN.instruction]);
    expect(names(form())).toEqual(["Tighten", "Clarify", "Add citation", "+ New action", "Save", "Save as new"]);
    expect(button(form(), "Save").disabled).toBe(true);
    await write(INSTRUCTION, "Drop the hedges.");
    await press(form(), "Save");
    expect(sentTo(SAVE)).toEqual([{ name: "Tighten", instruction: "Drop the hedges." }]);
    expect(form()!.textContent).toContain("Changed from the built-in.");
    expect(text(form()!.querySelector("[role=status]"))).toBe("Saved.");
    await press(form(), "Restore built-in");
    expect(sentTo(DELETE)).toEqual([{ name: "tighten" }]);
    expect(value(INSTRUCTION)).toBe(TIGHTEN.instruction);
    expect(names(form())).not.toContain("Restore built-in");
    expect(form()!.textContent).not.toContain("Changed from the built-in.");
  });

  it("saves under a new name only as a new action, which it then shows", async () => {
    await open("Edit actions");
    expect(button(form(), "Save as new").disabled).toBe(true);
    await write(NAME, "Numbers first");
    expect(button(form(), "Save").disabled).toBe(true);
    await press(form(), "Save as new");
    expect(sentTo(SAVE)).toEqual([{ name: "Numbers first", instruction: TIGHTEN.instruction }]);
    expect(chosen()).toBe("Numbers first");
    expect(names(form())).toContain("Delete");
    await press(form(), "Delete");
    expect(sentTo(DELETE)).toEqual([{ name: "Numbers first" }]);
    expect(chosen()).toBe("Tighten");
    expect(form()!.contains(document.activeElement)).toBe(true);
  });

  it("adds a new action, whose name must be free", async () => {
    await open("Edit actions", "Plain words");
    await press(form(), "+ New action");
    expect([value(NAME), value(INSTRUCTION)]).toEqual(["", ""]);
    expect(names(form())).toEqual(["Tighten", "Clarify", "Add citation", "Plain words", "+ New action", "Save"]);
    await write(INSTRUCTION, "Use words a new engineer knows.");
    expect(button(form(), "Save").disabled).toBe(true);
    await write(NAME, "plain Words");
    expect(alertOf()).toContain("There is already an action called “plain Words”");
    form()!.querySelector("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
    await settle();
    expect(sentTo(SAVE)).toEqual([]);
    await write(NAME, "Short words");
    await press(form(), "Save");
    expect(chosen()).toBe("Short words");
    await press(form(), "Clarify");
    expect(value(INSTRUCTION)).toBe("Make this clear.");
  });

  it("says why a save or a delete was refused, and keeps the words", async () => {
    await open("Edit actions", "Plain words");
    await press(form(), "Plain words");
    await write(INSTRUCTION, "Shorter.");
    const held = deferred();
    world.replies[SAVE] = [held.reply];
    await press(form(), "Save");
    expect(["Save", "Delete"].map((name) => button(form(), name).disabled)).toEqual([true, true]);
    held.done(refusal("Another change to the actions is under way. Try again in a moment."));
    await settle();
    expect(alertOf()).toContain("Another change to the actions is under way.");
    expect(value(INSTRUCTION)).toBe("Shorter.");
    world.replies[DELETE] = [() => refusal("There is no saved or changed action called `Plain words`.", 404)];
    await press(form(), "Delete");
    expect(alertOf()).toContain("There is no saved or changed action");
    expect(chosen()).toBe("Plain words");
  });

  it("starts on a new action when none could be read, and says why", async () => {
    world.replies[LIST] = [() => refusal("content/style/actions.json is damaged and cannot be read.")];
    await opened();
    await select("ends here");
    await press(bar(), "Edit actions");
    expect(names(form())).toEqual(["+ New action", "Save"]);
    expect(alertOf()).toContain("is damaged");
  });

  it("keeps a save's list when an older read answers after it", async () => {
    const held = deferred();
    await opened();
    world.replies[LIST] = [held.reply];
    await select("ends here");
    await press(bar(), "Ask for…");
    await write(WORDS, "Lead.");
    await tick();
    await write(NAME, "Result first");
    world.replies[ASK] = [() => refusal(REFUSED)];
    await press(form(), "Send to agent");
    held.done(answer({ command: "c", version: "1", notes: [], verb: "draft actions list", actions: BUILT_IN }));
    await settle();
    expect(names(bar())).toContain("My actions ▾");
  });
});
