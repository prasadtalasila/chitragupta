import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getDraftText } from "@/api/draftText";
import { Refusal } from "@/api/client";
import { getSections } from "@/api/feedback";
import { useAgentStore } from "@/stores/agent";

import { setUpFeedback } from "./feedback-data";
import { settle } from "./landing-dom";
import { DRAFT, OPENED } from "./sources-data";
import { button, click, disk, opened, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));
vi.mock("@/api/draftText", async (original) => {
  const real = await original<typeof import("@/api/draftText")>();
  return { ...real, saveDraftText: vi.fn(), getDraftText: vi.fn(real.getDraftText) };
});

const at = (title: string, level: number, start: number) => ({ title, level, start, end: start, lines: 1 });
const MD = [at("Twins", 1, 1), at("One", 2, 3), at("Inside", 3, 6), at("Two", 2, 8)];
const TEX = [at("Part", 1, 1), at("One", 2, 3), at("Deep", 4, 6), at("Sub", 3, 8)];
const HEAD = "Give me feedback on one section with the section-feedback skill.";
const TAIL = "Run review feedback with --json, so the comments show beside the text.";

const form = () => document.querySelector<HTMLElement>("[data-feedback-form]")!;
const select = () => form().querySelector<HTMLSelectElement>("[data-feedback-section]")!;
const options = () => [...select().options].map((one) => one.text);
const ask = () => click(document.querySelector<HTMLElement>("[data-feedback]")!);
const add = () => click(button(form(), "Add to prompt"));
const say = async (words: string) => {
  const box = form().querySelector<HTMLTextAreaElement>("[data-feedback-words]")!;
  box.value = words;
  box.dispatchEvent(new Event("input"));
  await settle();
};
const cursorTo = (line: number) => view().dispatch({ selection: { anchor: view().state.doc.line(line).from } });
const outline = (sections: object[]) => vi.mocked(getSections).mockResolvedValue({ sections } as never);

describe("the Feedback form", () => {
  beforeEach(() => {
    setUpFeedback();
    outline(MD);
  });
  afterEach(tearDown);

  it("starts on the section holding the cursor and lists no title", async () => {
    await opened();
    cursorTo(7);
    await ask();
    expect(getSections).toHaveBeenCalledWith(DRAFT);
    expect(options()).toEqual(["The text above the first section", "One", "Inside", "Two"]);
    expect(select().selectedIndex).toBe(2);
    await click(button(form(), "Cancel"));
    expect(form()).toBeNull();
    cursorTo(2);
    await ask();
    expect(select().selectedIndex).toBe(0);
  });

  it("fills the prompt with the section, its line and the person's words, and sends nothing", async () => {
    await opened();
    await ask();
    select().selectedIndex = 3;
    select().dispatchEvent(new Event("change"));
    await say("  Is it clear to a second-year student? ");
    await add();
    expect(useAgentStore().draftText).toBe([HEAD, `Draft: ${DRAFT}`, "Section: Two (line 8)", "Look for: Is it clear to a second-year student?", TAIL].join("\n"));
    expect(form()).toBeNull();
  });

  it("closes on Escape and reads no sections again", async () => {
    await opened();
    await ask();
    form().dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    await settle();
    expect(form()).toBeNull();
    expect(getSections).toHaveBeenCalledTimes(1);
  });

  it("leaves the person's words out when there are none, and names the text above the first section", async () => {
    await opened();
    await ask();
    await add();
    expect(useAgentStore().draftText).toBe([HEAD, `Draft: ${DRAFT}`, "Section: the text above the first section", TAIL].join("\n"));
  });

  it("names OpenCode's own copy of the skill", async () => {
    await opened();
    useAgentStore().session = { harness: "opencode" } as never;
    await ask();
    await add();
    expect(useAgentStore().draftText).toContain("with the section-feedback-opencode skill.");
  });

  it("says the agent will ask twice only while the draft is not handed to it", async () => {
    await opened();
    await ask();
    expect(text(form())).toContain("it will ask you twice");
    useAgentStore().session = { harness: "claude", binding: { draft: DRAFT } } as never;
    await settle();
    expect(text(form())).not.toContain("it will ask you twice");
  });

  it("waits for a Save, since the agent reads the file", async () => {
    await opened();
    view().dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    expect(document.querySelector<HTMLButtonElement>("[data-feedback]")!.disabled).toBe(true);
    expect(text()).toContain("Save first: the agent reads the saved file");
  });

  it("cuts a LaTeX draft at its chapters, sections and subsections", async () => {
    outline(TEX);
    vi.mocked(getDraftText).mockResolvedValue({ draft: "content/drafts/ch.tex", text: disk.text, expect: OPENED });
    await opened({ draft: "content/drafts/ch.tex" });
    await ask();
    expect(options()).toEqual(["The text above the first section", "Part", "One", "Sub"]);
  });

  it("says why the sections did not load, and adds nothing", async () => {
    vi.mocked(getSections).mockRejectedValue(new Refusal("no answer"));
    await opened();
    await ask();
    expect(text(form().querySelector("[role=alert]"))).toBe("The server is not answering.");
    expect(button(form(), "Add to prompt").disabled).toBe(true);
  });
});
