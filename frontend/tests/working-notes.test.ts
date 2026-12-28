import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { buffers } from "@/editor/buffers";

import { answer } from "./corpus-data";
import { stubResizeObserver, unmountAll } from "./helpers";
import { stubLanding } from "./landing-dom";
import { all, button, find, pageAt, press, refused, type Reply, shown, unfold, words } from "./pages-dom";
import { DRAFT, stepsAnswer, stepsEntry } from "./steps-data";

const KEPT = "# Kept evidence\n\n## `sample_dt_sync_2023`\n\nrelevance: the only comparison\nclaim: volume fell\nby 71 percent\nquote: a twin that knows\n";
const FILES: Record<string, string> = { "sections.md": "# Sections and their citekeys\n", "evidence.md": KEPT, "steering.md": "# Steering\n\nKeep it short.\n" };
const WRITE = "/api/draft/dossier/sections/write";

const section = (title: string) => ({ title, level: 2, start: 1, end: 4, lines: 3 });
const recorded = (title: string, note: string | null = null) => ({ title, note });
const sectionsPayload = (more: object = {}) => ({ verb: "draft dossier sections", command: "c", version: "1", notes: [], draft: DRAFT, citekeys: false, sections: [section("1. Introduction"), section("2. Renamed since"), section("References")], table: null, written: null, unattributed: [], recorded: [recorded("1. Introduction"), recorded("2. Keeping the twin true")], ...more });
const briefOf = (blocks: object[], missing: string[] = []) => ({ verb: "draft dossier brief", command: "c", version: "1", notes: [], dossier: "dt-overview/survey", section: "2. Keeping the twin true", evidence: "content/dossiers/dt-overview/survey/evidence.md", check: false, blocks, missing });
const BLOCK = { citekey: "sample_dt_sync_2023", block: KEPT.split("# Kept evidence\n\n")[1]! };

let observer: ReturnType<typeof stubResizeObserver>;
let files: Record<string, string>;
let saves: number;

beforeEach(() => {
  observer = stubLanding();
  files = { ...FILES };
  saves = 0;
});

afterEach(() => {
  buffers.clear();
  unmountAll();
});

const expectOf = () => String(saves).repeat(64);

function replies(more: Record<string, Reply> = {}): Record<string, Reply> {
  return {
    ...more,
    "/api/draft/dossier/file?": (path) => {
      const name = new URLSearchParams(path.split("?")[1]).get("name")!;
      if (files[name] === undefined) return refused(`\`${name}\` does not exist yet.`, 404, "not_found");
      return answer({ draft: DRAFT, name, text: files[name], expect: expectOf(), editable: name !== "evidence.md" });
    },
    [WRITE]: () => {
      files["sections.md"] = "# Sections and their citekeys\n\nmade from the draft\n";
      saves += 1;
      return answer(sectionsPayload({ citekeys: true, table: "t", written: "sections.md" }));
    },
    "/api/draft/dossier/sections?": () => answer(sectionsPayload()),
    "/api/draft/dossier/brief?": () => answer(briefOf([BLOCK])),
    ...more,
  };
}

const tabs = () => all("[data-working-notes] > [role=tablist] [role=tab]");
const tab = (name: string) => tabs().find((found) => words(found)!.startsWith(name))!;
async function go(name: string): Promise<void> {
  tab(name).dispatchEvent(new MouseEvent("mousedown", { bubbles: true, button: 0 }));
  await shown();
}

const text = () => words(find("[data-read-side]"));

async function editor(): Promise<HTMLElement> {
  await vi.waitFor(() => expect(find(".cm-content")).not.toBeNull(), { timeout: 5000 });
  return find(".cm-content");
}

describe("Working notes", () => {
  it("shows Sections, Evidence and Steering as tabs, each the dossier's own file", async () => {
    const { router, asked } = await pageAt(observer, "step=working-notes", replies());
    expect(tabs().map(words)).toEqual(["Sections", "Evidence", "Steering"]);
    expect(tab("Sections").getAttribute("aria-selected")).toBe("true");
    expect(text()).toContain("Sections and their citekeys");
    await go("Steering");
    expect(router.currentRoute.value.query.tab).toBe("steering");
    expect(text()).toContain("Keep it short.");
    await go("Evidence");
    expect(router.currentRoute.value.query.tab).toBe("evidence");
    expect(text()).toContain("the only comparison");
    await go("Sections");
    expect(router.currentRoute.value.query.tab).toBeUndefined();
    expect(asked("name=evidence.md").length).toBe(1);
  });

  it("says on the Sections tab whether the section map is there", async () => {
    const entry = stepsEntry();
    const stages = entry.stages.map((stage) => (stage.id === "draft" ? { ...stage, tasks: [...stage.tasks, { id: "map", label: "Map", state: "done" as const, commands: [], skill_steps: [], evidence: "" }] } : stage));
    await pageAt(observer, "step=working-notes", replies(), { steps: stepsAnswer({ ...entry, stages }) });
    expect(words(tab("Sections"))).toBe("Sections ✓, done");
  });

  it("shows the evidence read only, each field on a line of its own", async () => {
    await pageAt(observer, "step=working-notes&tab=evidence&mode=edit", replies());
    expect(words(find("[data-evidence-says]"))).toBe("Read only here: the agent keeps evidence.md. To change it, ask the agent, or open the file in a text editor.");
    expect(find("[data-mode=edit]")).toBeNull();
    expect(all("[data-read-text] .draft-field").map(words)).toEqual(["relevance", "claim", "quote"]);
    expect(find("[data-read-text] p").innerHTML.match(/<br>/g)).toHaveLength(2);
  });

  it("takes a section's kept evidence from the Evidence tab", async () => {
    const { asked, router } = await pageAt(observer, "step=working-notes&tab=evidence", replies());
    const choice = find<HTMLSelectElement>("[data-evidence-section]");
    expect([...choice.options].map((option) => option.text)).toEqual(["All sections", "1. Introduction", "2. Keeping the twin true"]);
    choice.value = "2. Keeping the twin true";
    choice.dispatchEvent(new Event("change"));
    await shown();
    expect(asked("/api/draft/dossier/brief?")).toEqual([`/api/draft/dossier/brief?${new URLSearchParams({ draft: DRAFT, section: "2. Keeping the twin true" })}`]);
    expect(words(find("[data-section-evidence]"))).toContain("the only comparison");
    expect(find("[data-read-side]")).toBeNull();
    expect(router.currentRoute.value.query.part).toBe("2. Keeping the twin true");
    choice.value = "";
    choice.dispatchEvent(new Event("change"));
    await shown();
    expect(router.currentRoute.value.query.part).toBeUndefined();
    expect(find("[data-section-evidence]")).toBeNull();
    expect(text()).toContain("the only comparison");
  });

  it("says which papers of the section have no evidence, and when it lists none", async () => {
    let answers = briefOf([BLOCK], ["sample_dt_factory_2022"]);
    await pageAt(observer, "step=working-notes&tab=evidence", replies({ "/api/draft/dossier/brief?": () => answer(answers) }));
    const choice = find<HTMLSelectElement>("[data-evidence-section]");
    const choose = async (value: string) => {
      choice.value = value;
      choice.dispatchEvent(new Event("change"));
      await shown();
    };
    await choose("1. Introduction");
    expect(words(find("[data-evidence-missing]"))).toBe("Nothing is kept for: sample_dt_factory_2022");
    answers = briefOf([]);
    await choose("2. Keeping the twin true");
    expect(words(find("[data-evidence-none]"))).toBe("sections.md lists no paper for this section.");
  });

  it("says why a section's evidence could not be read, and drops an answer for a section left", async () => {
    const waiting: ((value: unknown) => void)[] = [];
    const brief = vi.fn<Reply>(() => new Promise((settle) => waiting.push(settle)));
    await pageAt(observer, "step=working-notes&tab=evidence", replies({ "/api/draft/dossier/brief?": brief }));
    const choice = find<HTMLSelectElement>("[data-evidence-section]");
    for (const value of ["1. Introduction", "2. Keeping the twin true"]) {
      choice.value = value;
      choice.dispatchEvent(new Event("change"));
      await shown();
    }
    expect(words(find("[data-evidence-reading]"))).toBe("Reading the evidence…");
    waiting[0]!(await refused("the first"));
    waiting[1]!(await refused("No section matching it in sections.md.", 404, "not_found"));
    await shown();
    expect(words(find("[data-evidence-problem]"))).toBe("No section matching it in sections.md.");
    choice.value = "1. Introduction";
    choice.dispatchEvent(new Event("change"));
    await shown();
    choice.value = "";
    choice.dispatchEvent(new Event("change"));
    await shown();
    waiting[2]!(await answer(briefOf([BLOCK])));
    await shown();
    expect(find("[data-section-evidence]")).toBeNull();
  });

  it("says what is read of a section that sections.md holds twice", async () => {
    const twice = sectionsPayload({ recorded: [recorded("Results", "sections.md has 2 rows for this section."), recorded("Method")] });
    const { router } = await pageAt(observer, "step=working-notes&tab=evidence&part=Results", replies({ "/api/draft/dossier/sections?": () => answer(twice) }));
    expect(words(find("[data-evidence-note]"))).toBe("sections.md has 2 rows for this section.");
    await router.replace({ query: { ...router.currentRoute.value.query, part: "Method" } });
    await shown();
    expect(find("[data-evidence-note]")).toBeNull();
  });

  it("points to the Sections tab where sections.md holds no section", async () => {
    await pageAt(observer, "step=working-notes&tab=evidence", replies({ "/api/draft/dossier/sections?": () => answer(sectionsPayload({ recorded: [] })) }));
    expect(find("[data-evidence-section]")).toBeNull();
    expect(words(find("[data-no-sections]"))).toBe("sections.md holds no section yet, so the evidence of one section cannot be shown. Write it from the draft first.Go to Sections");
    await press(button("Go to Sections"));
    expect(tab("Sections").getAttribute("aria-selected")).toBe("true");
    expect(document.activeElement).toBe(tab("Sections"));
  });

  it("says why sections.md could not be read, and not that it is empty", async () => {
    const note = "sections.md is not UTF-8 text.\nSave it as UTF-8, and try again.";
    await pageAt(observer, "step=working-notes&tab=evidence", replies({ "/api/draft/dossier/sections?": () => answer(sectionsPayload({ recorded: [], notes: [note] })) }));
    expect(find("[data-sections-note]").textContent).toBe(note);
    expect(find("[data-no-sections]")).toBeNull();
    expect(text()).toContain("the only comparison");
  });

  it("offers no section when the draft's headings cannot be read", async () => {
    await pageAt(observer, "step=working-notes&tab=evidence", replies({ "/api/draft/dossier/sections?": () => refused("no") }));
    expect(find("[data-evidence-section]")).toBeNull();
    expect(find("[data-no-sections]")).toBeNull();
    expect(text()).toContain("the only comparison");
  });

  it("writes sections.md from the draft, after asking, and shows it", async () => {
    const { bodies } = await pageAt(observer, "step=working-notes", replies());
    await press(button("Write it from the draft…"));
    expect(words(find("[data-replace-sections]"))).toContain("This replaces sections.md with the draft's headings and the papers cited under each.");
    expect(bodies(WRITE)).toEqual([]);
    await press(button("Cancel"));
    expect(find("[data-replace-sections]")).toBeNull();
    await press(button("Write it from the draft…"));
    await press(button("Replace it"));
    expect(bodies(WRITE)).toEqual([{ draft: DRAFT }]);
    expect(text()).toContain("made from the draft");
    expect(find("[data-replace-sections]")).toBeNull();
  });

  it("writes a sections.md that is not there yet at once, and opens it in the editor too", async () => {
    delete files["sections.md"];
    const { bodies } = await pageAt(observer, "step=working-notes&mode=edit", replies());
    await press(button("Write it from the draft"));
    expect(bodies(WRITE)).toEqual([{ draft: DRAFT }]);
    expect((await editor()).textContent).toContain("made from the draft");
  });

  it("says why sections.md could not be written", async () => {
    await pageAt(observer, "step=working-notes", replies({ [WRITE]: () => refused("No headings in it.") }));
    await press(button("Write it from the draft…"));
    await press(button("Replace it"));
    expect(words(find("[data-sections-problem]"))).toBe("No headings in it.");
  });

  it("keeps unsaved text in one tab while another is open, and then writes nothing over it", async () => {
    await pageAt(observer, "step=working-notes&tab=steering&mode=edit", replies());
    const content = await editor();
    const { EditorView } = await import("@codemirror/view");
    EditorView.findFromDOM(content)!.dispatch({ changes: { from: 0, insert: "MINE " } });
    await shown();
    expect(words(tab("Steering"))).toBe("Steering· unsaved");
    await go("Sections");
    expect(words(tab("Steering"))).toBe("Steering· unsaved");
    expect(button("Write it from the draft…").disabled).toBe(false);
    EditorView.findFromDOM(await editor())!.dispatch({ changes: { from: 0, insert: "ALSO " } });
    await shown();
    expect(button("Write it from the draft…").disabled).toBe(true);
    expect(words(find("#sections-wait"))).toBe("Save first: the editor has unsaved changes.");
    await go("Steering");
    expect((await editor()).textContent).toContain("MINE # Steering");
  });

  it("reads the open file again after the agent's turn, and keeps the forms under More", async () => {
    const { asked } = await pageAt(observer, "step=working-notes&tab=evidence", replies());
    await unfold("[data-notes-more]");
    expect(all("[data-notes-more] [data-run]").map((found) => found.dataset.run)).toEqual(["GET /api/draft/dossier/sections", "GET /api/draft/dossier/brief"]);
    expect(asked("name=evidence.md")).toHaveLength(1);
  });
});
