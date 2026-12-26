import { RectangleMarker } from "@codemirror/view";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { useRewriteStore } from "@/cards/rewrite/store";
import { useConnectionStore } from "@/stores/connection";
import { useLayoutStore } from "@/stores/layout";

import { SESSION, settle } from "./agent-dom";
import { answer } from "./corpus-data";
import { bar, button, CHAPTER, deferred, DRAFT, ID, mine, names, OPENED, opened, press, REFUSED, refusal, select, selected, sentTo, setUp, tearDown, text, view, world } from "./rewrite-dom";

const ASK = "/api/agent/rewrite";
const ACTIONS = ["Tighten", "Clarify", "Add citation", "Ask for…", "Edit actions"];
const CARRY = ["Copy to…", "Move to…"];
const BUSY = "The agent is busy. Wait for it, or stop it.";

const reason = () => text(document.querySelector("[data-rewrite-blocked]"));
const said = () => document.querySelector("[data-rewrite] [role=alert]");

beforeEach(setUp);
afterEach(tearDown);

describe("the rewrite actions in the selection bar", () => {
  it("stand before Copy and Move in Edit view, after the words without the citations", async () => {
    await opened();
    await select("drifts slowly [@sample_dt_sync_2023]");
    expect(names(bar())).toEqual([...ACTIONS, ...CARRY]);
    expect(text(document.querySelector("[data-rewrite-count]"))).toBe("2 words");
    await select("slowly");
    expect(text(document.querySelector("[data-rewrite-count]"))).toBe("1 word");
  });

  it("stand alone for a LaTeX draft, whose Read view opens no bar", async () => {
    await opened("edit", { draft: CHAPTER });
    await select("drifts slowly");
    expect(names(bar())).toEqual(ACTIONS);
    expect(document.querySelector("[data-selection-count]")).toBeNull();
    tearDown();
    await opened("split", { draft: CHAPTER });
    document.getSelection()!.selectAllChildren(document.querySelector("[data-read-side] [data-tex-read]")!);
    document.dispatchEvent(new Event("selectionchange"));
    await settle();
    expect(bar()).toBeNull();
  });

  it("are left out for a selection in Read view and for a dossier's file", async () => {
    await opened("read");
    document.getSelection()!.selectAllChildren(document.querySelector("[data-read] p")!);
    document.dispatchEvent(new Event("selectionchange"));
    await settle();
    expect(names(bar())).toEqual(CARRY);
    expect(document.querySelector("[data-rewrite]")).toBeNull();
    tearDown();
    await opened("edit", { name: "scope.md" });
    await select("ends here");
    expect(bar()).toBeNull();
  });

  it("ask in one click, with the saved file's fingerprint and columns in characters, then clear the selection", async () => {
    const { agent } = await opened();
    agent.choice = { model: "m", effort: "low" };
    useLayoutStore().setCollapsed("agent", true);
    await select("drifts slowly");
    const held = deferred();
    world.replies[ASK] = [held.reply];
    await press(bar(), "Tighten");
    expect(selected()).toBe("drifts slowly");
    expect(names(bar())).toContain("Tighten");
    await press(bar(), "Tighten");
    held.done(answer({ id: ID }, 202));
    await settle();
    const span = { from_line: 3, from_col: 5, to_line: 3, to_col: 18 };
    expect(sentTo(ASK)).toEqual([{ tab: agent.tab, draft: DRAFT, expect: OPENED, span, action: "tighten", model: "m", effort: "low" }]);
    expect(useRewriteStore().asked).toEqual([{ id: ID, draft: DRAFT }]);
    expect([selected(), bar()]).toEqual(["", null]);
    expect(useLayoutStore().collapsed.agent).toBe(false);
  });

  it("leave a narrow screen where it is, and words selected since as they are", async () => {
    await opened();
    useLayoutStore().setWidth(375);
    useLayoutStore().setCollapsed("agent", true);
    await select("drifts slowly");
    const held = deferred();
    world.replies[ASK] = [held.reply];
    await press(bar(), "Clarify");
    await select("ends here");
    held.done(answer({ id: ID }, 202));
    await settle();
    expect(selected()).toBe("ends here");
    expect(useLayoutStore().collapsed.agent).toBe(true);
  });

  it("ask still when the selection was given up while the request was on its way", async () => {
    await opened();
    await select("ends here");
    const held = deferred();
    world.replies[ASK] = [held.reply];
    await press(bar(), "Tighten");
    view().dispatch({ selection: { anchor: 0 } });
    held.done(answer({ id: ID }, 202));
    await settle();
    expect(view().state.selection.main.from).toBe(0);
    expect(useRewriteStore().asked).toHaveLength(1);
  });

  it("say why the server refused, beside themselves, until the selection changes", async () => {
    await opened();
    await select("ends here");
    world.replies[ASK] = [() => refusal(REFUSED)];
    await press(bar(), "Tighten");
    expect(text(said())).toBe(REFUSED);
    expect(names(bar())).toEqual([...ACTIONS, ...CARRY]);
    expect(selected()).toBe("ends here");
    expect(useRewriteStore().asked).toEqual([]);
    await select("ends");
    expect(said()).toBeNull();
  });

  it("attach afresh and ask once more when the server let the session go", async () => {
    const { agent } = await opened();
    const attach = vi.spyOn(agent, "attach").mockResolvedValue();
    world.replies[ASK] = [() => answer({ detail: "this tab has no agent session; open one first" }, 404)];
    await select("ends here");
    await press(bar(), "Tighten");
    expect(attach).toHaveBeenCalledOnce();
    expect(sentTo(ASK)).toHaveLength(2);
    expect(bar()).toBeNull();
  });

  it("give way to a reason, the unsaved text before the place and the place before the agent", async () => {
    const { agent } = await opened();
    await select("ends here.\n\nThen");
    expect(reason()).toBe("⚠ Select words within one paragraph.");
    expect(names(bar())).toEqual(CARRY);
    agent.running = true;
    await settle();
    expect(reason()).toContain("Select words within one paragraph.");
    await select("ends here");
    expect(reason()).toBe(`⚠ ${BUSY}`);
    view().dispatch({ changes: { from: view().state.doc.length, insert: "x" } });
    await settle();
    expect(reason()).toBe("⚠ Save first: the agent reads the saved file");
  });

  it("follow an edit that leaves the selection, once it is saved", async () => {
    await opened();
    await select("ends here");
    view().dispatch({ changes: { from: 0, insert: "One. " } });
    document.querySelector<HTMLButtonElement>("[data-editor-save]")!.click();
    await settle();
    await press(bar(), "Tighten");
    expect(sentTo(ASK)[0]).toMatchObject({ expect: "f".repeat(64), span: { from_line: 3 } });
  });

  it("say when the agent cannot be asked, as a summary does, but not for a draft handed to it", async () => {
    const { agent } = await opened();
    await select("ends here");
    useConnectionStore().link = "offline";
    await settle();
    expect(reason()).toBe("⚠ The agent is not connected.");
    useConnectionStore().link = "connected";
    agent.pending = [{} as never];
    await settle();
    expect(reason()).toBe("⚠ Answer the agent's question first.");
    agent.pending = [];
    agent.session = { ...SESSION, binding: { draft: DRAFT, new: false, snapshot: "s", gate: "unchecked" } };
    await settle();
    expect(names(bar())).toEqual([...ACTIONS, ...CARRY]);
  });

  it("offer My actions only once one is saved, and what is left when the actions cannot be read", async () => {
    world.rows.push(mine("Numbers first"));
    await opened();
    await select("ends here");
    expect(names(bar())).toEqual(["Tighten", "Clarify", "Add citation", "My actions ▾", "Ask for…", "Edit actions", ...CARRY]);
    tearDown();
    setUp();
    world.replies["/api/draft/actions/list"] = [() => refusal("content/style/actions.json is damaged and cannot be read.")];
    await opened();
    await select("ends here");
    expect(names(bar())).toEqual(["Ask for…", "Edit actions", ...CARRY]);
    expect(text(said())).toBe("content/style/actions.json is damaged and cannot be read.");
  });

  it("are reached with Tab from the editor, which Shift+Tab and an empty selection leave alone", async () => {
    await opened();
    const content = document.querySelector<HTMLElement>(".cm-content")!;
    const tab = (fields: KeyboardEventInit = {}, on = content) => on.dispatchEvent(new KeyboardEvent("keydown", { key: "Tab", bubbles: true, cancelable: true, ...fields }));
    expect(tab()).toBe(true);
    await select("ends here");
    expect(tab({ shiftKey: true })).toBe(true);
    expect(tab({}, document.querySelector<HTMLElement>("[data-editor-save]")!)).toBe(true);
    expect(tab()).toBe(false);
    expect(document.activeElement).toBe(button(bar(), "Tighten"));
  });

  it("keep the words marked while the focus is elsewhere, and leave the browser's own selection as it was", async () => {
    await opened();
    await select("ends here");
    const held = vi.spyOn(RectangleMarker, "forRange").mockReturnValue([new RectangleMarker("cm-held", 0, 0, 10, 10)]);
    const line = [...document.querySelectorAll(".cm-line")].find((found) => found.textContent!.includes("ends here"))!;
    const before = line.innerHTML;
    expect(document.querySelector(".cm-held")).toBeNull();
    button(bar(), "Tighten").focus();
    await vi.waitFor(() => expect(document.querySelector(".cm-held")).not.toBeNull());
    expect(held.mock.lastCall![2]).toMatchObject({ from: view().state.doc.toString().indexOf("ends here") });
    expect(line.innerHTML).toBe(before);
    view().focus();
    await vi.waitFor(() => expect(document.querySelector(".cm-held")).toBeNull());
  });
});
