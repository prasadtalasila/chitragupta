import { describe, expect, it } from "vitest";

import { alignLines } from "@/book/alignLines";
import { currentStage, stageRows } from "@/book/stages";
import { bookStageUrl, STAGE_NAMES } from "@/book/stageUrl";
import { specProblems } from "@/book/specProblems";

import { BOOK, pipeline } from "./book-data";

describe("the stages", () => {
  it("map the core's five stops to three, the outline's state being the sign-off's or the spec's problem", () => {
    expect(stageRows(pipeline()).map((found) => [found.id, found.label, found.state])).toEqual([
      ["outline", "Outline", "changed"],
      ["chapters", "Chapters", "pending"],
      ["assemble", "Assemble", "blocked"],
    ]);
    const stops = pipeline().stops.map((found) => (found.id === "spec" ? { ...found, state: "problems" as const } : found));
    expect(stageRows(pipeline({ stops }))[0]!.state).toBe("problems");
  });

  it.each([
    ["spec", "outline"],
    ["signoff_1", "outline"],
    ["chapters", "chapters"],
    ["assemble", "assemble"],
    ["signoff_2", "assemble"],
  ] as const)("name the current stage for the stop %s", (current, stage) => {
    expect(currentStage(pipeline({ current }))).toBe(stage);
  });

  it("are the one place that turns a stage into a link", () => {
    expect(Object.keys(STAGE_NAMES)).toEqual(["outline", "chapters", "assemble"]);
    expect(bookStageUrl("outline", BOOK)).toBe(`/book/${BOOK}?stop=outline`);
  });
});

describe("the outline's helpers", () => {
  it("keeps the spec problems and drops the count and path, or the whole message when it has none", () => {
    expect(specProblems("[spec] one\n[spec] two\n2 problem(s) in /x/spec.md.")).toEqual(["[spec] one", "[spec] two"]);
    expect(specProblems("The outline changed since it was read.")).toEqual(["The outline changed since it was read."]);
  });

  it("says each chapter as the CLI does, without its draft's path", () => {
    expect(
      alignLines({
        verb: "draft spec align",
        command: "c",
        version: "1",
        notes: [],
        spec: "p",
        title: "T",
        findings: 1,
        chapters: [
          { id: "a", title: "A", section_described: false, findings: 0 },
          { id: "b", title: "B", section_described: true, written: false, draft: "d.md", findings: 1 },
          { id: "c", title: "C", section_described: true, written: true, draft: "d.md", findings: 0, not_authored: [], not_declared: [], renamed: [], out_of_order: false },
          { id: "d", title: "D", section_described: true, written: true, draft: "d.md", findings: 1, not_authored: ["x"], not_declared: ["y"], renamed: [["p", "q"]], out_of_order: true },
        ],
      }),
    ).toEqual([
      "a: A",
      "  described at chapter level; nothing to align.",
      "b: B",
      "  not written yet.",
      "c: C",
      "  aligned.",
      "d: D",
      "  not authored: x",
      "  not declared: y",
      "  renamed: p -> q",
      "  out of order: the sections are all here, in a different sequence.",
    ]);
  });
});
