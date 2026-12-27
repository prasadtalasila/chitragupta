import { EditorView } from "@codemirror/view";
import { describe, expect, it, vi } from "vitest";

import { sameLine } from "@/document/place";
import { bufferKey, buffers } from "@/editor/buffers";
import { useAgentStore } from "@/stores/agent";
import { useHoldsStore } from "@/stores/holds";
import { useLayoutStore } from "@/stores/layout";

import { SESSION } from "./agent-dom";
import { answer } from "./corpus-data";
import { binding } from "./draft-dom";
import { asked, FIRST, NOTES, outlinePayload, outlineServer, SURVEY } from "./outline-data";
import { split } from "./outline-dom";
import { settle } from "./paper-dom";

const view = (name: string) => document.querySelector<HTMLElement>(`[data-outline-view="${name}"]`)!;
const pressed = () => [...document.querySelectorAll<HTMLElement>("[data-outline-view][aria-pressed=true]")].map((found) => found.dataset.outlineView);
const off = () => ["split", "edit", "read", "sections"].map((name) => view(name).getAttribute("aria-disabled"));
const reason = () => document.querySelector("[data-held]")?.textContent ?? null;
const kept = () => document.querySelector("[data-kept-text]");

async function hold(now: boolean, draft = SURVEY): Promise<void> {
  useHoldsStore().elsewhere[draft] = now;
  await settle();
  await settle();
}

async function press(name: string): Promise<void> {
  view(name).click();
  await settle();
}

const file = (text: string, letter: string) => answer({ draft: SURVEY, name: "outline.md", text, expect: letter.repeat(64), editable: true });

describe("the outline of a draft the agent holds", () => {
  it("holds Scope, Outline, Sections and Steering to Read too, and gives them back: the outline", async () => {
    outlineServer();
    await split("closed");
    for (const from of ["edit", "split"]) {
      await press(from);
      await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-editor")).not.toBeNull());
      await hold(true);
      expect([pressed(), off()]).toEqual([["read"], ["true", "true", null, null]]);
      expect(reason()).toBe("The agent may change outline.md while it writes this draft. Take the draft back to edit it.");
      await press("edit");
      expect([pressed(), document.querySelector("[data-edit-side]")]).toEqual([["read"], null]);
      await hold(false);
      expect([pressed(), off(), reason()]).toEqual([["read"], [null, null, null, null], null]);
    }
  });

  it("takes the draft back from its own line, and not for another tab's agent", async () => {
    outlineServer();
    await split("closed");
    await hold(true);
    expect(document.querySelector("[data-take-back-here]")).toBeNull();
    await hold(false);
    const agent = useAgentStore();
    agent.$patch({ session: { ...SESSION, binding: binding(SURVEY) } });
    await settle();
    const bind = vi.spyOn(agent, "bind").mockResolvedValue();
    document.querySelector<HTMLElement>("[data-take-back-here]")!.click();
    expect(bind).toHaveBeenCalledWith(null);
  });

  it("reads Sections again once kept text is saved from the save-first question", async () => {
    const fetcher = outlineServer();
    buffers.set(bufferKey(SURVEY, "outline.md"), { text: "# Mine\n", expect: "e".repeat(64) });
    await split("closed");
    const before = asked(fetcher, "/api/draft/dossier/outline").length;
    buffers.delete(bufferKey(SURVEY, "outline.md"));
    await settle();
    expect(asked(fetcher, "/api/draft/dossier/outline").length).toBe(before + 1);
  });

  it("keeps Sections, which follows what the agent writes", async () => {
    let written = file(`# Survey\n\n## ${FIRST}\n`, "e");
    const fetcher = outlineServer({ file: () => written });
    await split("closed");
    const tick = vi.spyOn(globalThis, "setInterval");
    await hold(true);
    expect(pressed()).toEqual(["sections"]);
    const every = tick.mock.calls.filter(([, ms]) => ms === 2000).at(-1)![0] as () => void;
    const before = asked(fetcher, "/api/draft/dossier/outline").length;
    every();
    await settle();
    expect(asked(fetcher, "/api/draft/dossier/outline").length).toBe(before);
    written = file("# Survey\n\n## Another\n", "a");
    every();
    await settle();
    expect(asked(fetcher, "/api/draft/dossier/outline").length).toBe(before + 1);
    await press("read");
    expect(document.querySelector("[data-read]")!.textContent).toContain("Another");
    tick.mockRestore();
  });

  it("shows an outline the agent makes where there was none", async () => {
    const plan = { exists: false, file: () => answer({ refusal: { reason: "not_found", message: "`outline.md` does not exist yet.", exit_code: 1 } }, 404) as Promise<unknown> };
    outlineServer(plan);
    await split("closed");
    const tick = vi.spyOn(globalThis, "setInterval");
    await hold(true);
    expect([document.querySelector("[data-outline-view]"), reason()]).toEqual([null, null]);
    Object.assign(plan, { exists: true, file: () => file("# Survey\n", "a") });
    (tick.mock.calls.filter(([, ms]) => ms === 2000).at(-1)![0] as () => void)();
    await settle();
    expect(pressed()).toEqual(["sections"]);
    tick.mockRestore();
  });

  it("keeps unsaved words, and says so in Sections and in Read", async () => {
    outlineServer();
    await split("closed");
    await press("edit");
    await vi.waitFor(() => expect(document.querySelector("[data-edit-side] .cm-editor")).not.toBeNull());
    EditorView.findFromDOM(document.querySelector("[data-edit-side] .cm-editor") as HTMLElement)!.dispatch({ changes: { from: 0, insert: "Mine. " } });
    await settle();
    await hold(true);
    expect(buffers.get(bufferKey(SURVEY, "outline.md"))!.text).toContain("Mine. ");
    expect(kept()!.textContent).toContain("You have unsaved text here.");
    await press("sections");
    expect(document.querySelector("[data-outline-unsaved]")).not.toBeNull();
    await hold(false);
    await press("read");
    kept()!.querySelector("button")!.click();
    await settle();
    expect(pressed()).toEqual(["edit"]);
  });

  it("turns Side by side off for the agent's reason where the outline has half the pane", async () => {
    outlineServer({ outline: () => answer(outlinePayload()) });
    await split("search", 1000);
    useLayoutStore().setWidth(1440);
    expect(view("split").getAttribute("aria-describedby")).not.toBe("draft-held");
    await hold(true);
    expect(view("split").getAttribute("aria-describedby")).toBe("draft-held");
    await hold(false, NOTES);
    expect(view("edit").getAttribute("aria-disabled")).toBe("true");
  });
});

describe("the reader's line in a text written again", () => {
  it.each([
    ["one", "a\nb\nc", "x\na\nb\nc", 2, 3],
    ["a line that was changed, by the next one", "a\nb\nc", "x\na\nB\nc", 2, 3],
    ["a last line that was changed, by the one before", "a\nb", "x\na\nB", 2, 3],
    ["none written twice, or empty", "a\n\na\nb", "a\n\na\nx\nb", 1, 2],
    ["one now written twice", "a\nb\nc", "x\nb\nb\nc", 2, 3],
    ["no line left", "a\nb", "x\ny\nz", 2, 2],
    ["never above the first", "a\nb\nc", "c", 1, 1],
  ])("is found by %s", (_, before, after, line, found) => {
    expect(sameLine(before, after, line)).toBe(found);
  });
});
