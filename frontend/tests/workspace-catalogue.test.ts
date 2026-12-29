import { describe, expect, it } from "vitest";

import { CHAPTER_VIEWS } from "@/book/chapters";
import { ASSEMBLE_VIEWS, BOOK_ROWS, OUTLINE_VIEWS } from "@/book/rows";
import { CORPUS_VIEWS } from "@/corpus/views";
import { READ_VIEWS, WRITE_VIEWS } from "@/runs/specs";
import { CATALOGUE, GROUPS, GUIDED_IDS, markOf, MERGED, mergedOf, prepMarks, type Run, stepOf } from "@/workspace/catalogue";
import { readTicks, ticksKey } from "@/workspace/ticks";

import { FILLED_MARK } from "@/steps/marks";
import { stepsEntry } from "./steps-data";

const TOKENS: Run = "GET /api/draft/tokens/show";
const TOOLBAR: readonly Run[] = ["GET /api/draft/gate", "POST /api/draft/dossier/stamp"];
const NEW_DRAFT: readonly Run[] = [
  "POST /api/draft/dossier/init",
  "POST /api/draft/dossier/init/outline",
  "POST /api/draft/dossier/init/style",
  "POST /api/draft/dossier/init/draft",
  "POST /api/draft/spec/init",
];
const EXCLUDED: Readonly<Record<Run, string>> = {
  "GET /api/profile/card/list": "The Profiles screen lists the cards; no step does.",
  "GET /api/profile/card/show": "The card editor opens a card; no step does.",
  "GET /api/profile/card/check": "The card editor lists a card's problems; no step does.",
  "POST /api/profile/card/copy": "The Profiles screen copies a sample to edit; no step does.",
  "POST /api/profile/card/knows": "The Reader card on a draft marks a term known; no step does.",
  "POST /api/profile/card/delete": "The card editor deletes a card; no step does.",
  "GET /api/review/reader": "The Reader card and the Checks page read the report; they come with those screens.",
  "GET /api/review/reader/brief": "Read as... asks for the card's brief; it comes with that dialog.",
  "POST /api/review/reader/move": "Reader knows this moves a draft's findings to a copy; it comes with that card.",
  "GET /api/draft/dossier/list": "The webapp reads it for its own lists of drafts.",
  "GET /api/draft/figures": "The paper reader shows a paper's figures among its passages.",
  "GET /api/draft/tldr/show": "The Corpus screen shows a paper's summary beside its row.",
  "POST /api/draft/dossier/mark-revision": "Nothing posts it: the snapshot dialog's tick starts a revision pass with the snapshot, in one write.",
  "GET /api/review/activity": "The Activity screen reads it, outside every step and corpus view.",
  "GET /api/corpus/pdf": "The paper reader asks it whether there is a PDF to show.",
  "GET /api/draft/paper": "The paper reader's PDF asks it which passage a selection is in.",
};

const SHARED: Readonly<Record<Run, string>> = {
  [TOKENS]: "A draft's Cost › Tokens is the corpus's Cost › Tokens narrowed to that draft.",
};

function homes(): Map<string, string[]> {
  const found = new Map<string, string[]>();
  const add = (run: string, home: string) => found.set(run, [...(found.get(run) ?? []), home]);
  for (const step of CATALOGUE) for (const run of [...step.runs, ...(step.also ?? [])]) add(run, `step ${step.id}`);
  for (const [stop, runs] of Object.entries(BOOK_ROWS)) for (const run of runs!) add(run, `book ${stop}`);
  for (const run of OUTLINE_VIEWS) add(run, "book outline");
  for (const run of ASSEMBLE_VIEWS) add(run, "book assemble");
  for (const run of CHAPTER_VIEWS) add(run, "book chapters");
  for (const run of TOOLBAR) add(run, "toolbar");
  for (const view of CORPUS_VIEWS) for (const run of view.runs) add(run, `corpus ${view.id}`);
  for (const run of NEW_DRAFT) add(run, "new draft");
  for (const run of Object.keys(EXCLUDED)) add(run, "excluded");
  return found;
}

describe("the step catalogue", () => {
  it("gives every read and write view exactly one home", () => {
    const views = [...READ_VIEWS.map((view) => `GET ${view.path}`), ...WRITE_VIEWS.map((view) => `POST ${view.path}`)];
    const found = homes();
    expect(views.filter((view) => found.get(view)?.length !== (view in SHARED ? 2 : 1))).toEqual([]);
    expect(found.get("GET /api/review/authorship")).toEqual(["step checks"]);
    expect(found.get("POST /api/draft/dossier/declare-author")).toEqual(["step checks"]);
    expect(found.get(TOKENS)).toEqual(["step tokens", "corpus tokens"]);
    expect([...found.keys()].filter((run) => !views.includes(run))).toEqual([]);
  });

  it("starts a revision pass from the snapshot dialog alone", () => {
    const sources = Object.entries(import.meta.glob<string>("../src/**/*.{ts,vue}", { query: "?raw", import: "default", eager: true })).filter(([path]) => !path.includes("/generated/"));
    expect(sources.filter(([, text]) => text.includes("dossier/mark-revision")).map(([path]) => path)).toEqual([]);
    expect(sources.filter(([, text]) => text.includes('name: "new_revision"')).map(([path]) => path)).toEqual(["../src/versions/VersionsView.vue"]);
  });

  it("hosts the dossier discover route on no generic runs view", () => {
    const discover = "GET /api/draft/dossier/discover";
    expect(CORPUS_VIEWS.filter((view) => view.kind === "runs" && view.runs.includes(discover))).toEqual([]);
    expect(CORPUS_VIEWS.filter((view) => view.runs.includes(discover)).map((view) => view.id)).toEqual(["usage"]);
    expect(homes().get(discover)).toEqual(["corpus usage"]);
  });

  it("starts guided with the owner's steps, in the groups' order", () => {
    expect(GROUPS.map((group) => group.label)).toEqual(["Prepare", "Draft", "Review", "Cost", "Backup", "Dossier"]);
    expect(GUIDED_IDS.map((id) => stepOf(id)!.label)).toEqual([
      "Scope",
      "Outline",
      "Skeleton",
      "Content",
      "Render",
      "Checks",
      "Style",
      "Report",
      "Tokens",
      "Versions",
    ]);
    expect(CATALOGUE.filter((step) => step.group === "dossier" && step.guided)).toEqual([]);
    expect(stepOf("carries")).toMatchObject({ group: "draft", label: "Carries", view: "carries", runs: [], guided: false, marks: [] });
    expect(GUIDED_IDS).not.toContain("carries");
    expect(new Set(CATALOGUE.map((step) => step.id)).size).toBe(CATALOGUE.length);
    expect(stepOf("nothing")).toBeNull();
  });

  it("sends the references and a paper's summary to Content, and the language to Scope", () => {
    expect(["references", "tldr", "language"].map((id) => stepOf(id)!.id)).toEqual(["content", "content", "scope"]);
    expect([homes().get("POST /api/draft/references"), homes().get("POST /api/draft/dossier/set-language")]).toEqual([["step content"], ["step scope"]]);
  });

  it("sends the evidence file to Render", () => {
    expect(stepOf("evidence-sidecar")!.id).toBe("render");
    expect(homes().get("POST /api/draft/evidence")).toEqual(["step render"]);
  });

  it("holds the learnt style and the paper notes in Style, on its second tab", () => {
    expect(stepOf("style")).toMatchObject({ label: "Style", view: "style", guided: true, runs: [], marks: ["check.prose"] });
    expect(["style-notes", "style-sample"].map((id) => mergedOf(id)!.opens)).toEqual([{ step: "style", tab: "papers" }, { step: "style", tab: "papers" }]);
    const own = ["GET /api/draft/style", "POST /api/draft/style/fix", "POST /api/draft/style/dismiss", "POST /api/draft/style/restore", "GET /api/draft/style-notes/show", "GET /api/draft/dossier/style", "POST /api/draft/dossier/style/from"];
    expect(own.map((run) => homes().get(run))).toEqual(own.map(() => ["step style"]));
  });

  it("holds one Backup step", () => {
    expect(CATALOGUE.filter((step) => step.group === "backup").map((step) => [step.id, step.guided])).toEqual([
      ["versions", true],
    ]);
  });

  it("names only steps that are gone among the merged ones, each opening a step that is there", () => {
    const ids = CATALOGUE.map((step) => step.id);
    expect(Object.keys(MERGED).filter((id) => ids.includes(id))).toEqual([]);
    expect(Object.values(MERGED).filter((found) => !ids.includes(found.opens.step))).toEqual([]);
    expect(["evidence", "draft", "check", "output", "rollback"].map((id) => stepOf(id)!.id)).toEqual(["outline", "content", "report", "render", "versions"]);
    expect([mergedOf("retrieval")!.opens, mergedOf("evidence")!.opens]).toEqual([{ step: "outline", retrieval: "open" }, { step: "outline", retrieval: "open" }]);
    expect(stepOf("constructor")).toBeNull();
  });

  it("marks a step from the stage or task it maps to, and nothing for the rest", () => {
    const entry = stepsEntry();
    const words = (id: string) => markOf(stepOf(id)!, entry)?.words ?? null;
    expect([words("scope"), words("outline"), words("content"), words("report"), words("style"), words("upkeep")]).toEqual([
      "done",
      "not used",
      "pending",
      "done",
      null,
      null,
    ]);
    const noAgenda = { ...entry, stages: entry.stages.map((stage) => (stage.id === "check" ? { ...stage, tasks: [] } : stage)) };
    expect(markOf(stepOf("report")!, noAgenda)?.words).toBe("pending");
    expect(markOf(stepOf("scope")!, null)).toBeNull();
  });

  it("marks a filled-in step that has not run yet as half done", () => {
    const entry = stepsEntry();
    const filled = { ...entry, stages: entry.stages.map((stage) => (stage.id === "outline" ? { ...stage, state: "current" as const, filled: true } : stage)) };
    expect(markOf(stepOf("outline")!, filled)).toEqual(FILLED_MARK);
    expect(FILLED_MARK).toEqual({ icon: "◐", words: "filled in, not run yet" });
    expect(markOf(stepOf("scope")!, filled)?.words).toBe("done");
  });

  it("says each prep step is done, filled in or empty", () => {
    const entry = stepsEntry();
    const filled = { ...entry, stages: entry.stages.map((stage) => (stage.id === "outline" ? { ...stage, state: "current" as const, filled: true } : stage)) };
    expect(prepMarks(entry)).toEqual({ scope: "done", outline: "empty", evidence: "done" });
    expect(prepMarks(filled)).toEqual({ scope: "done", outline: "filled", evidence: "done" });
    expect(prepMarks(null)).toEqual({ scope: "empty", outline: "empty", evidence: "empty" });
  });
});

describe("the ticks", () => {
  function storage(items: Record<string, string> = {}): Storage {
    return { getItem: (key: string) => items[key] ?? null } as Storage;
  }

  it("reads the ticked ids in the catalogue's order, or the guided steps", () => {
    const key = ticksKey("d.md");
    expect(key).toBe("chitragupta.steps.d.md");
    expect(readTicks(storage({ [key]: '["carries","scope","gone"]' }), "d.md")).toEqual(["scope", "carries"]);
    expect(readTicks(storage(), "d.md")).toEqual(GUIDED_IDS);
    expect(readTicks(storage({ [key]: "{}" }), "d.md")).toEqual(GUIDED_IDS);
    expect(readTicks(storage({ [key]: "not json" }), "d.md")).toEqual(GUIDED_IDS);
    expect(readTicks(null, "d.md")).toEqual(GUIDED_IDS);
  });

  it.each([
    ["an old step", ["content", "snapshot"], ["content", "versions"]],
    ["an old step and its new page", ["versions", "rollback", "scope"], ["scope", "versions"]],
    ["only old steps", ["restore", "snapshot", "mark-revision"], ["versions"]],
    ["an unknown step", ["gone", "redline", "constructor"], ["versions"]],
    ["Retrieval", ["content", "retrieval"], ["outline", "content"]],
    ["References and TL;DR", ["scope", "references", "tldr"], ["scope", "content"]],
    ["Language", ["language", "content"], ["scope", "content"]],
    ["Style notes and Style sample", ["content", "style-notes", "style-sample"], ["content", "style"]],
    ["none of them", ["upkeep", "content"], ["content", "upkeep"]],
    ["nothing", [], []],
  ])("moves a saved tick to the page that took it over: %s", (_, kept, ticked) => {
    expect(readTicks(storage({ [ticksKey("d.md")]: JSON.stringify(kept) }), "d.md")).toEqual(ticked);
  });
});
