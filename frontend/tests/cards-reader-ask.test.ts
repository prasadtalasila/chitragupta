import { readFileSync } from "node:fs";
import path from "node:path";

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { getSections } from "@/api/feedback";
import { listCards } from "@/api/profile";
import { getReading } from "@/api/reader";
import { onlyReading } from "@/cards/reader/ask";
import { useAgentStore } from "@/stores/agent";
import { useLayoutStore } from "@/stores/layout";
import { useShellStore } from "@/stores/shell";
import { useStepsStore } from "@/stores/steps";

import { SESSION } from "./agent-dom";
import { settle } from "./landing-dom";
import { hoursAgo, reading, state } from "./reader-data";
import { change, NONE_YET, prompt, refused, setUpReader } from "./reader-dom";
import { DRAFT } from "./sources-data";
import { button, buttons, click, opened as shownInEdit, tearDown, text, view } from "./sources-dom";

vi.mock("@/api/sources", () => ({ getSources: vi.fn(), recheckSources: vi.fn(), runSupport: vi.fn(), acceptSources: vi.fn(), unacceptSources: vi.fn() }));
vi.mock("@/api/reader", () => ({ getReading: vi.fn(), markKnown: vi.fn(), forgetKnown: vi.fn(), fileAgenda: vi.fn() }));
vi.mock("@/api/profile", () => ({ COPY: "/api/profile/card/copy", listCards: vi.fn(), getCard: vi.fn(), saveCard: vi.fn() }));
vi.mock("@/api/feedback", () => ({ placeFeedback: vi.fn(), getSections: vi.fn() }));

const at = (title: string, level: number, start: number) => ({ title, level, start, end: start, lines: 1 });
const PARTS = [at("Twins", 1, 1), at("Method", 2, 3), at("Results", 3, 6), at("Results", 2, 84)];
const HEAD = "Read this draft as the reader on a card with the reader-read-through skill.";

const form = () => document.querySelector<HTMLElement>("[data-read-as-form]")!;
const field = <T extends HTMLElement = HTMLSelectElement>(name: string) => form().querySelector<T>(`[data-read-as-${name}]`)!;
const names = (name: string) => [...field(name).options].map((one) => [one.text.trim(), one.disabled]);
const ask = () => click(document.querySelector<HTMLElement>("[data-read-as]")!);
const add = () => click(button(form(), "Add to prompt"));
const session = (fields: object) => useAgentStore().$patch({ session: { ...SESSION, binding: { draft: DRAFT }, ...fields } as never });
// The agent writes the draft, unless a test says otherwise.
async function opened(): Promise<void> {
  await shownInEdit();
  session({});
}

describe("Read as…", () => {
  beforeEach(() => {
    setUpReader();
    vi.mocked(getSections).mockResolvedValue({ sections: PARTS } as never);
  });
  afterEach(tearDown);

  it("stands beside Feedback…, on the card the draft was read with last, for the whole draft", async () => {
    vi.mocked(getReading).mockResolvedValue(reading({ states: [state("ece", { read: hoursAgo(9) }), state("mine")] }));
    await opened();
    expect(document.querySelector("[data-feedback]")!.compareDocumentPosition(document.querySelector("[data-read-as]")!)).toBe(Node.DOCUMENT_POSITION_FOLLOWING);
    await ask();
    expect(names("card")).toEqual([["ECE (sample)", false], ["ECE + ME (yours)", false], ["Broken (has problems)", true]]);
    expect(field("card").value).toBe("mine");
    expect(names("part").map(([name]) => name)).toEqual(["The whole draft", "Method", "Results (line 6)", "Results (line 84)"]);
    await add();
    expect(prompt()).toBe([HEAD, `Draft: ${DRAFT}`, "Card: mine", "Part: the whole draft"].join("\n"));
    expect(form()).toBeNull();
  });

  it("starts on the first card that can be used when nobody has read the draft, or its last card is gone", async () => {
    vi.mocked(getReading).mockResolvedValue(null);
    await opened();
    await ask();
    expect(field("card").value).toBe("ece");
    await click(button(form(), "Cancel"));
    expect(form()).toBeNull();
  });

  it("lists the draft's own reader first, and starts on it until the draft was read as another", async () => {
    vi.mocked(getReading).mockResolvedValue(null);
    await opened();
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: { reader: "A plant engineer." } as never, problem: null };
    await ask();
    expect(names("card")[0]).toEqual(["This draft's reader: A plant engineer.", false]);
    expect(field("card").value).toBe("draft-reader");
    await add();
    expect(prompt()).toBe(["Read this draft as its own reader with the reader-read-through skill.", `Draft: ${DRAFT}`, "Card: draft-reader", "Part: the whole draft"].join("\n"));
    expect([onlyReading(prompt(), { draft: DRAFT, card: "draft-reader" }), onlyReading(prompt(), { draft: DRAFT, card: "ece" })]).toEqual([true, false]);
  });

  it("starts on the card it was read with last, though the draft describes a reader", async () => {
    await opened();
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: { reader: "A plant engineer." } as never, problem: null };
    await ask();
    expect(field("card").value).toBe("mine");
  });

  it("starts on the draft's own card, before the last reader used, and keeps another pick", async () => {
    await opened();
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: { reader: "A plant engineer.", card: "ece" } as never, problem: null };
    await ask();
    expect(names("card")).toEqual([["This draft's reader: A plant engineer.", false], ["ECE (this draft's card)", false], ["ECE + ME (yours)", false], ["Broken (has problems)", true]]);
    expect(field("card").value).toBe("ece");
    await change(field("card"), "mine");
    await change(field("part"), "0");
    expect(field("card").value).toBe("mine");
    await add();
    expect(prompt()).toContain("Card: mine");
  });

  it.each(["gone", "broken"])("names the draft's card that cannot be used, and starts on the last reader: %s", async (card) => {
    await opened();
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: { card } as never, problem: null };
    await ask();
    expect(names("card").filter(([name]) => String(name).includes("cannot be used"))).toEqual([[`${card} (cannot be used)`, true]]);
    expect(names("card").map(([name]) => name)).not.toContain("Broken (this draft's card)");
    expect(field("card").value).toBe("mine");
  });

  it("names a part by its title, and by its line too where the title repeats", async () => {
    await opened();
    await ask();
    await change(field("card"), "ece");
    await change(field("part"), "0");
    await add();
    expect(prompt()).toContain("Card: ece\nPart: Method");
    expect(prompt()).not.toContain("line");
    useAgentStore().draftText = "";
    await ask();
    await change(field("part"), "2");
    await add();
    expect(prompt()).toContain("Part: Results, line 84");
  });

  it("offers no box to leave the earlier chapters out", async () => {
    await opened();
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: { title: "Chapter two" } as never, problem: null };
    await ask();
    expect(form().querySelectorAll("input")).toHaveLength(0);
    expect(text(form())).not.toMatch(/by itself|earlier chapters/);
    await add();
    expect(prompt()).not.toContain("Alone");
  });

  it("is off with unsaved changes, and says to save first, once", async () => {
    await opened();
    view().dispatch({ changes: { from: 0, insert: "x" } });
    await settle();
    const off = document.querySelector<HTMLButtonElement>("[data-read-as]")!;
    expect(off.disabled).toBe(true);
    expect(text(document.getElementById(off.getAttribute("aria-describedby")!))).toBe("Save first: the agent reads the saved file");
    expect(text().split("Save first").length).toBe(2);
  });

  it("names OpenCode's own copy of a skill only where that is asked", async () => {
    await opened();
    session({ harness: "codex" });
    await ask();
    expect(form().querySelector("[data-read-as-harness]")).toBeNull();
    await add();
    expect(prompt()).toContain("with the reader-read-through skill.");
  });

  it("says why the cards, or the sections could not be read", async () => {
    vi.mocked(getSections).mockRejectedValueOnce(refused("No outline."));
    await opened();
    await ask();
    expect(text(form().querySelector("[role=alert]"))).toBe("No outline.");
    expect(button(form(), "Add to prompt").disabled).toBe(true);
  });

  it("says why there is no card to choose", async () => {
    vi.mocked(getReading).mockRejectedValue(NONE_YET);
    vi.mocked(listCards).mockRejectedValue(refused("The folder cannot be read."));
    await opened();
    await ask();
    expect(text(form().querySelector("[role=alert]"))).toBe("The folder cannot be read.");
    expect(button(form(), "Add to prompt").disabled).toBe(true);
  });
});

describe("Read as… with OpenCode, which starts no other agent", () => {
  beforeEach(() => {
    setUpReader();
    vi.mocked(getSections).mockResolvedValue({ sections: PARTS } as never);
  });
  afterEach(tearDown);

  it.each([
    ["has begun", { resumed: false }, true],
    ["was taken up again", { resumed: true }, false],
  ])("fills nothing in a conversation that %s, and offers a new one", async (_, fields, prompted) => {
    await opened();
    session({ harness: "opencode", ...fields });
    if (prompted) useAgentStore().receive({ kind: "prompt", seq: 9, agent: null, turn: 1, text: "Write it" });
    const pane = vi.spyOn(useLayoutStore(), "setCollapsed");
    await ask();
    expect(text(form().querySelector("[data-read-as-harness]"))).toBe("OpenCode starts no separate agent here, and this conversation may have written the draft, so the reading needs a new conversation. Start one below, then press Read as… again.");
    expect(buttons(form())).toEqual(["New conversation…", "Cancel"]);
    form().querySelector("form")!.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
    await settle();
    expect([prompt(), form() === null]).toEqual(["", false]);
    await click(button(form(), "New conversation…"));
    await vi.waitFor(() => expect(useShellStore().newConversationOpen).toBe(true));
    expect([prompt(), form()]).toEqual(["", null]);
    expect(pane).toHaveBeenCalledWith("agent", false);
    useShellStore().newConversationOpen = false;
  });

  it("hands a new conversation the reading itself, as the skill words it", async () => {
    await opened();
    useStepsStore().drafts[DRAFT] = { state: "ready", entry: { dossier: "content/dossiers/dt-overview/survey" } as never, problem: null };
    session({ harness: "opencode" });
    await ask();
    expect(text(form().querySelector("[data-read-as-harness]"))).toBe("OpenCode starts no separate agent here, so this new conversation does the reading: send the request as its first message.");
    await add();
    expect(prompt()).toBe(
      ["Read `.claude/skills/reader-read-through/references/reading.md` and do what it says.", `Draft: ${DRAFT}`, "Scope: content/dossiers/dt-overview/survey/scope.md", "Card: mine", "Part: the whole draft"].join("\n"),
    );
    const skill = readFileSync(path.resolve(__dirname, "../../.claude/skills/reader-read-through/SKILL.md"), "utf8");
    expect(/```text\n(.*?)```/s.exec(skill)![1]!.split("\n").map((line) => line.split(":")[0]!).filter(Boolean)).toEqual(prompt().split("\n").map((line) => line.split(":")[0]!));
  });

  it("leaves the scope out while the dossier's place is not known", async () => {
    await opened();
    session({ harness: "opencode" });
    await ask();
    await add();
    expect(prompt()).not.toContain("Scope:");
  });
});
