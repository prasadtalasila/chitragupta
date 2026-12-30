import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { bufferKey, buffers } from "@/editor/buffers";

import { answer } from "./corpus-data";
import { FAILING, FAILING_TITLE } from "./draft-dom";
import { disk, draftAt, editor, hold, NOTHING, readText, reset, ticks, type } from "./held-dom";
import { stubResizeObserver, unmountAll } from "./helpers";
import { button as named, landingAt, settle, stubLanding, treeItem } from "./landing-dom";
import { all, button, find, press, refused, shown, words } from "./pages-dom";
import { DRAFT } from "./steps-data";

let observer: ReturnType<typeof stubResizeObserver>;

beforeEach(() => {
  observer = stubLanding();
  reset();
});

afterEach(() => {
  unmountAll();
  buffers.clear();
  ticks.clear();
  vi.restoreAllMocks();
});

describe("Hand to agent with unsaved text", () => {
  const files = () => all("[data-unsaved-file]").map(words);
  const claimed = (asked: (part: string) => string[]) => asked("/api/agent/scope").length;

  it("asks to save first when Hand to agent is pressed with unsaved text", async () => {
    buffers.set(bufferKey(DRAFT, "steering.md"), { text: "# Mine\n", expect: "0".repeat(64) });
    const { asked } = await draftAt(observer, "step=content&mode=edit");
    await type("Mine. ");
    await press("[data-hand]");
    expect(words(find("[role=dialog] h2"))).toBe("Save your changes first?");
    expect(files()).toEqual(["The draft", "steering.md"]);
    expect(claimed(asked)).toBe(0);
    await press(button("Cancel"));
    expect([find("[role=dialog]"), claimed(asked)]).toEqual([null, 0]);
    expect((await editor()).state.doc.toString()).toContain("Mine. ");
  });

  it("saves the open editor and the text kept from another page, and then hands over", async () => {
    const { asked } = await draftAt(observer, "step=working-notes&tab=steering&mode=edit");
    await type("Mine. ");
    await press(all("[data-working-notes] [role=tab]").find((found) => words(found)!.startsWith("Sections"))!);
    all("[data-working-notes] [role=tab]").find((found) => words(found)!.startsWith("Sections"))!.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
    await shown();
    expect(buffers.size).toBe(1);
    await type("Ours. ");
    await press("[data-hand]");
    expect(files()).toEqual(["sections.md", "steering.md"]);
    await press("[data-save-hand]");
    await vi.waitFor(() => expect(claimed(asked)).toBe(1));
    expect([disk.files["steering.md"], disk.files["sections.md"], buffers.size]).toEqual(["Mine. # Steering\n", "Ours. # Sections\n", 0]);
    await hold();
    expect(all("[data-working-notes] [role=tab]").map(words)).toEqual(["Sections", "Evidence", "Steering"]);
  });

  it.each([true, false])("hands nothing over when the draft could not be saved, its editor open: %s", async (isOpen) => {
    const { asked } = await draftAt(observer, isOpen ? "step=content&mode=edit" : "step=tokens");
    if (isOpen) await type("Mine. ");
    else buffers.set(bufferKey(DRAFT), { text: "# Mine\n", expect: "0".repeat(64) });
    if (!isOpen) await press('[data-step-id="content"]');
    disk.conflict = NOTHING;
    await press("[data-hand]");
    await press("[data-save-hand]");
    await vi.waitFor(() => expect(words(find("[role=dialog] [role=alert]"))).toBe("The draft: This file changed on disk since you opened it, perhaps by the agent or in a terminal."));
    expect(claimed(asked)).toBe(0);
    await press(button("Cancel"));
    if (isOpen) expect((await editor()).state.doc.toString()).toContain("Mine. ");
    else expect(buffers.get(bufferKey(DRAFT))!.text).toBe("# Mine\n");
  });

  it("names the Save that failed with the draft's editor closed", async () => {
    const { asked } = await draftAt(observer, "step=tokens", { "/api/draft/text": () => answer({ detail: "boom" }, 500) });
    buffers.set(bufferKey(DRAFT), { text: "# Mine\n", expect: "0".repeat(64) });
    await press('[data-step-id="content"]');
    await press("[data-hand]");
    await press("[data-save-hand]");
    await vi.waitFor(() => expect(words(find("[role=dialog] [role=alert]"))).toBe("The draft: The Save failed (500: boom)."));
    expect(claimed(asked)).toBe(0);
  });

  it("keeps text typed after the question, and offers it after Take back", async () => {
    await draftAt(observer, "step=content&mode=edit");
    await type("Mine. ");
    await hold();
    expect(words(find("[data-kept-text]"))).toContain("You have unsaved text here.");
    expect(buffers.get(bufferKey(DRAFT))!.text).toContain("Mine. ");
    await press('[data-step-id="scope"]');
    await press('[data-step-id="content"]');
    expect(words(find("[data-kept-text]"))).toContain("You have unsaved text here.");
    await hold(null);
    await press(button("Open it in Edit"));
    expect((await editor()).state.doc.toString()).toContain("Mine. ");
  });

  it("says nothing is unsaved once the kept text is saved, though the hand-over is then cancelled", async () => {
    const { asked } = await draftAt(observer, "step=scope");
    await hold("content/drafts/dt-overview/other.md");
    await press("[data-tool][data-mode=edit]");
    await type("Mine. ");
    await press('[data-step-id="content"]');
    await press('[data-step-id="scope"]');
    await press("[data-tool][data-mode=read]");
    expect(find("[data-kept-text]")).toBeNull();
    await press('[data-step-id="content"]');
    await press('[data-step-id="scope"]');
    expect(words(find("[data-kept-text]"))).toContain("You have unsaved text here.");
    const steps = asked("steps=true").length;
    await press("[data-hand]");
    await press("[data-save-hand]");
    await vi.waitFor(() => expect(words(find("[role=dialog] h2"))).toBe("Hand this draft to the agent?"));
    await press(button("Cancel"));
    expect(readText()).toContain("Mine. # Scope Broad.");
    expect(asked("steps=true").length).toBeGreaterThan(steps);
    expect([disk.files["scope.md"], find("[data-kept-text]")]).toEqual(["Mine. # Scope\n\nBroad.\n", null]);
  });

  it("shows the kept text, once saved, when the agent then refuses the draft", async () => {
    await draftAt(observer, "step=content&mode=edit", { "/api/agent/scope": () => refused("This draft is open for writing in another tab", 409, "conflict") });
    await type("Mine. ");
    await press('[data-step-id="scope"]');
    await press('[data-step-id="content"]');
    await press("[data-tool][data-mode=read]");
    await press('[data-step-id="scope"]');
    await press('[data-step-id="content"]');
    expect(readText()).not.toContain("Mine.");
    await press("[data-hand]");
    await press("[data-save-hand]");
    await vi.waitFor(() => expect(readText()).toContain("Mine."));
    expect([find("[data-held]"), find("[data-kept-text]")]).toEqual([null, null]);
  });

  it("asks on the strip of an unwritten draft too, and hands nothing over when that is cancelled", async () => {
    disk.files[NOTHING] = "# Twins\n";
    const { asked } = await draftAt(observer, "step=content");
    buffers.set(bufferKey(DRAFT, "scope.md"), { text: "# Mine\n", expect: "e".repeat(64) });
    await press("[data-prep-hand]");
    expect(files()).toEqual(["scope.md"]);
    await press(button("Cancel"));
    expect([find("[role=dialog]"), claimed(asked), buffers.size]).toEqual([null, 0, 1]);
    await press("[data-prep-hand]");
    disk.conflict = "scope.md";
    await press("[data-save-hand]");
    expect(words(find("[role=dialog] [role=alert]"))).toContain("scope.md: This file changed on disk");
  });

  it("asks to save the text kept unsaved before it hands the draft over from Continue", async () => {
    const { fetcher, router } = await landingAt(observer);
    buffers.set(bufferKey(FAILING, "scope.md"), { text: "# Mine\n", expect: "e".repeat(64) });
    treeItem(FAILING_TITLE).click();
    await settle();
    named("Agent").click();
    await vi.waitFor(() => expect(document.querySelector("[data-unsaved-file]")?.textContent).toBe("scope.md"));
    const posted = (at: string) => (fetcher.mock.calls as unknown[][]).filter(([path]) => path === at).length;
    expect([posted("/api/agent/scope"), router.currentRoute.value.path]).toEqual([0, "/"]);
    named("Cancel").click();
    await settle();
    expect([document.querySelector("[data-unsaved-file]"), posted("/api/agent/scope"), buffers.size]).toEqual([null, 0, 1]);
    named("Agent").click();
    await vi.waitFor(() => expect(document.querySelector("[data-save-hand]")).not.toBeNull());
    document.querySelector<HTMLElement>("[data-save-hand]")!.click();
    await vi.waitFor(() => expect(router.currentRoute.value.path).toBe("/drafts/dt-overview/survey"), { timeout: 10_000 });
    expect([posted("/api/draft/dossier/file"), posted("/api/agent/scope"), buffers.size]).toEqual([1, 1, 0]);
  });
});
