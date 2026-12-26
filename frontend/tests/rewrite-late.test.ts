import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { settle } from "./agent-dom";
import { answer } from "./corpus-data";
import { alertOf, bar, BUILT_IN, button, deferred, form, mine, names, open, opened, press, refusal, select, selected, sentTo, setUp, tearDown, text, tick, value, view, world, write } from "./rewrite-dom";

const ASK = "/api/agent/rewrite";
const SAVE = "/api/draft/actions/save";
const LIST = "/api/draft/actions/list";
const WORDS = "[data-own-words]";
const NAME = "[data-action-name]";
const INSTRUCTION = "[data-action-instruction]";
const CHANGED = "The selection or the text changed, so nothing was sent.";

const rows = (verb: string, actions: object[]) => answer({ command: "c", version: "1", notes: [], verb: `draft actions ${verb}`, actions });
const saved = () => rows("save", [...BUILT_IN, mine("Result first", "Lead.")]);
const disabled = () => [...form()!.querySelectorAll<HTMLInputElement>("input, textarea")].map((found) => found.disabled);

async function saving() {
  await open("Ask for…");
  await write(WORDS, "Lead.");
  await tick();
  await write(NAME, "Result first");
  const held = deferred();
  world.replies[SAVE] = [held.reply];
  await press(form(), "Send to agent");
  return async () => {
    held.done(saved());
    await settle();
  };
}

beforeEach(setUp);
afterEach(tearDown);

describe("a request whose action is still being saved", () => {
  it("is not sent once Cancel has closed the form", async () => {
    const done = await saving();
    await press(form(), "Cancel");
    await done();
    expect(sentTo(SAVE)).toHaveLength(1);
    expect(sentTo(ASK)).toEqual([]);
  });

  it("is not sent for other words selected meanwhile, and says so", async () => {
    const done = await saving();
    const at = view().state.doc.toString().indexOf("drifts slowly");
    view().dispatch({ selection: { anchor: at, head: at + 13 } });
    await done();
    expect(sentTo(ASK)).toEqual([]);
    expect(alertOf()).toBe(CHANGED);
    await press(form(), "Send to agent");
    expect(sentTo(ASK)).toEqual([expect.objectContaining({ action: "Result first", span: { from_line: 3, from_col: 5, to_line: 3, to_col: 18 } })]);
  });

  it("is not sent once lines were typed above, saved or not", async () => {
    const done = await saving();
    view().dispatch({ changes: { from: 0, insert: "One.\n\n" } });
    await done();
    expect(sentTo(ASK)).toEqual([]);
    expect(alertOf()).toBe("Save first: the agent reads the saved file");
    tearDown();
    setUp();
    const again = await saving();
    view().dispatch({ changes: { from: 0, insert: "One.\n\n" } });
    document.querySelector<HTMLButtonElement>("[data-editor-save]")!.click();
    await settle();
    await again();
    expect(sentTo(ASK)).toEqual([]);
    expect(alertOf()).toBe(CHANGED);
  });

  it("goes with the name and words it was sent with, whatever is typed since", async () => {
    const done = await saving();
    expect(disabled()).toEqual([true, true, true]);
    await write(NAME, "Other name");
    await write(WORDS, "Other words.");
    await done();
    expect(sentTo(ASK)[0]).toMatchObject({ action: "Result first" });
    await select("ends here");
    await press(bar(), "Ask for…");
    expect(value(WORDS)).toBe("Other words.");
    expect(button(form(), "Send to agent").disabled).toBe(false);
  });
});

describe("My actions over text that changed", () => {
  it("send nothing with unsaved text", async () => {
    await open("My actions ▾", "Numbers first");
    view().dispatch({ changes: { from: 0, insert: "x" } });
    await press(form(), "Numbers first Lead with the numbers.");
    expect(sentTo(ASK)).toEqual([]);
    expect(text(document.querySelector("[data-rewrite-blocked]"))).toContain("Save first");
  });

  it("send nothing for a place that cannot be rewritten", async () => {
    await open("My actions ▾", "Numbers first");
    const run = button(form(), "Numbers first Lead with the numbers.");
    view().dispatch({ selection: { anchor: 0, head: 7 } });
    run.click();
    await settle();
    expect(sentTo(ASK)).toEqual([]);
  });

  it("leave the menu when they were deleted elsewhere", async () => {
    await open("My actions ▾", "Numbers first");
    world.rows = [...BUILT_IN];
    world.replies[ASK] = [() => refusal("There is no action called `Numbers first`.", 404)];
    await press(form(), "Numbers first Lead with the numbers.");
    expect(names(bar())).not.toContain("My actions ▾");
    expect(text(bar()!.querySelector("[role=alert]"))).toContain("There is no action called");
  });
});

describe("Edit actions while a write is under way", () => {
  it("keeps what was typed meanwhile, on the action that was saved", async () => {
    await open("Edit actions");
    await press(form(), "+ New action");
    await write(NAME, "Result first");
    await write(INSTRUCTION, "Lead.");
    const held = deferred();
    world.replies[SAVE] = [held.reply];
    await press(form(), "Save");
    expect(disabled()).toEqual([true, true]);
    expect(button(form(), "Clarify").disabled).toBe(true);
    await write(NAME, "Result next");
    await write(INSTRUCTION, "Lead with the lag.");
    held.done(saved());
    await settle();
    expect(text(form()!.querySelector('[aria-pressed="true"]'))).toBe("Result first");
    expect([value(NAME), value(INSTRUCTION)]).toEqual(["Result next", "Lead with the lag."]);
    expect(disabled()).toEqual([false, false]);
  });

  it("shows a save's list though a read asked for later answered first", async () => {
    await open("Edit actions");
    await press(form(), "+ New action");
    await write(NAME, "Result first");
    await write(INSTRUCTION, "Lead.");
    const held = deferred();
    world.replies[SAVE] = [held.reply];
    await press(form(), "Save");
    world.replies[LIST] = [() => rows("list", BUILT_IN)];
    const { useRewriteStore } = await import("@/cards/rewrite/store");
    await useRewriteStore().load();
    held.done(saved());
    await settle();
    expect(names(form())).toContain("Result first");
    expect(button(form(), "Delete").disabled).toBe(false);
  });
});

describe("the bar by keyboard and by ear", () => {
  const key = (on: Element, init: KeyboardEventInit) => on.dispatchEvent(new KeyboardEvent("keydown", { bubbles: true, cancelable: true, ...init }));
  const content = () => document.querySelector(".cm-content");

  it("goes back to the editor on Escape, and on Shift+Tab from its first button only", async () => {
    await opened();
    await select("ends here");
    button(bar(), "Clarify").focus();
    key(button(bar(), "Clarify"), { key: "Tab", shiftKey: true });
    key(button(bar(), "Clarify"), { key: "Tab" });
    key(button(bar(), "Clarify"), { key: "a" });
    expect(document.activeElement).toBe(button(bar(), "Clarify"));
    key(button(bar(), "Clarify"), { key: "Escape" });
    expect(document.activeElement).toBe(content());
    button(bar(), "Tighten").focus();
    expect(key(button(bar(), "Tighten"), { key: "Tab" })).toBe(true);
    expect(key(button(bar(), "Tighten"), { key: "Tab", shiftKey: true })).toBe(false);
    expect(document.activeElement).toBe(content());
    expect(selected()).toBe("ends here");
  });

  it("keeps the keys of Read view's bar as they were", async () => {
    await opened("read");
    document.getSelection()!.selectAllChildren(document.querySelector("[data-read] p")!);
    document.dispatchEvent(new Event("selectionchange"));
    await settle();
    expect(key(button(bar(), "Copy to…"), { key: "Escape" })).toBe(true);
    expect(key(button(bar(), "Copy to…"), { key: "Tab", shiftKey: true })).toBe(true);
  });

  it("announces a reason once it is there, and not again while it stays the same", async () => {
    await opened();
    await select("ends here.\n\nThen");
    const status = bar()!.querySelector("[data-rewrite] [role=status]")!;
    expect(status.textContent).toBe("");
    await new Promise((done) => setTimeout(done, 150));
    expect(status.textContent).toBe("Select words within one paragraph.");
    expect(document.querySelector("[data-rewrite-blocked]")!.getAttribute("aria-hidden")).toBe("true");
    const changes: MutationRecord[] = [];
    const watching = new MutationObserver((found) => changes.push(...found));
    watching.observe(status, { childList: true, characterData: true, subtree: true });
    await select("here.\n\nThen more");
    expect(bar()!.querySelector("[data-rewrite] [role=status]")).toBe(status);
    expect(changes).toEqual([]);
    await select("ends here");
    expect(status.textContent).toBe("");
    watching.disconnect();
  });
});
