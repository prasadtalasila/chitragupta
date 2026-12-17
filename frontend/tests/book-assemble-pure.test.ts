import { describe, expect, it } from "vitest";

import { checks, currentRun, elapsed, fileGroups, findings, progress, ready, RULE_WORDS, STEP_MARKS, totalSize, viewOf } from "@/book/assemble";

import { assembly, pipeline, STARTED } from "./book-data";

const SIGNED = pipeline({ spec: { ...pipeline().spec!, state: "signed", recorded: "abc123", chapters: null } });

function accepted(count: number, of: number) {
  const base = pipeline().units!;
  const chapters = Array.from({ length: of }, (_, index) => ({ ...base.chapters[0]!, id: `ch-${index}`, title: `Chapter ${index}`, state: index < count ? ("accepted" as const) : ("stale" as const) }));
  return pipeline({ ...SIGNED, units: { ...base, chapters } });
}

describe("what must hold before assembling", () => {
  it("names each condition, whether it holds, and the stage that fixes it", () => {
    const found = checks(accepted(2, 2), "A. Author");
    expect(found.map((each) => [each.id, each.ok, each.stage])).toEqual([
      ["outline", true, "outline"],
      ["chapters", true, "chapters"],
      ["author", true, "outline"],
    ]);
    expect(found[0]!.note).toBe("digest abc123");
    expect(found[1]!.note).toBe("2 of 2");
    expect(found[2]!.note).toBe('the outline has an "- author:" line');
    expect(ready(found)).toBe(true);
  });

  it("says which chapters are not accepted, three of them at most", () => {
    const found = checks(accepted(1, 6), "A");
    expect(found[1]!.ok).toBe(false);
    expect(found[1]!.note).toBe("1 of 6: Chapter 1 is stale, Chapter 2 is stale, Chapter 3 is stale, and more");
    expect(checks(accepted(4, 5), "A")[1]!.note).toBe("4 of 5: Chapter 4 is stale");
  });

  it("says an outline that is not signed is not, with the sign-off's own words", () => {
    const found = checks(pipeline(), "A");
    expect(found[0]).toMatchObject({ ok: false, note: "Changed since sign-off: ch-staleness." });
    expect(ready(found)).toBe(false);
  });

  it("says so when the outline does not parse, or holds no chapter", () => {
    const broken = pipeline({ spec: null, units: null, stops: pipeline().stops.filter((found) => found.id !== "signoff_1") });
    expect(checks(broken, null).map((each) => each.note).slice(0, 2)).toEqual(["The outline does not parse.", "The outline does not parse."]);
    const empty = pipeline({ ...SIGNED, units: { ...pipeline().units!, chapters: [] } });
    expect(checks(empty, "A")[1]).toMatchObject({ ok: false, note: "The outline has no chapters." });
  });

  it("holds nothing back for want of an author, which the dialog supplies for the build", () => {
    const found = checks(accepted(2, 2), null);
    expect(found[2]).toMatchObject({ ok: false, note: 'the outline has no "- author:" line; name one in the dialog, for that build only' });
    expect(ready(found)).toBe(true);
    expect(checks(accepted(2, 2), "")[2]!.ok).toBe(false);
  });
});

describe("what the page shows of a run", () => {
  it("is running while a job runs, idle with no record, and done or stopped by the record", () => {
    expect(viewOf(null, true)).toBe("running");
    expect(viewOf(assembly(), true)).toBe("running");
    expect(viewOf(null, false)).toBe("idle");
    expect(viewOf(assembly(), false)).toBe("done");
    for (const state of ["blocked", "failed", "interrupted", "running"] as const) expect(viewOf(assembly({ state }), false)).toBe("stopped");
  });

  it("takes a record as this job's only when it began at or after the job did", () => {
    expect(currentRun(null, STARTED)).toBeNull();
    expect(currentRun(assembly(), STARTED)).not.toBeNull();
    expect(currentRun(assembly({ started: "2026-12-17T21:00:00+00:00" }), STARTED)).toBeNull();
  });

  it("counts the steps from the one running, or from those that ended", () => {
    expect(progress(assembly({ state: "running" }, { gate: "running", pdf: "pending" }))).toBe("Step 6 of 10");
    const waiting = assembly({ state: "running" }, Object.fromEntries(["units", "registry", "back_matter", "fragments", "compose", "gate", "pdf", "split", "formats", "scans"].map((id) => [id, "pending" as const])));
    expect(progress(waiting)).toBe("Step 1 of 10");
    expect(progress(assembly())).toBe("Step 10 of 10");
  });

  it("says how long a run took, or has taken", () => {
    expect(elapsed("2026-12-17T21:41:00Z", "2026-12-17T21:41:45Z", new Date())).toBe("45 s");
    expect(elapsed("2026-12-17T21:41:00Z", null, new Date("2026-12-17T21:42:12Z"))).toBe("1 min 12 s");
    expect(elapsed("2026-12-17T21:41:00Z", "2026-12-17T23:44:00Z", new Date())).toBe("2 h 3 min");
    expect(elapsed("2026-12-17T21:41:00Z", "2026-12-17T21:40:00Z", new Date())).toBe("0 s");
  });

  it("has a word and a mark for every state and every rule", () => {
    for (const mark of Object.values(STEP_MARKS)) expect([mark.icon, mark.words]).not.toContain("");
    expect(RULE_WORDS).toEqual({ stops: "stops on failure", reports: "reports only" });
  });
});

describe("what a run built", () => {
  it("groups the files by what they are for, in reading order, and leaves out an empty group", () => {
    expect(fileGroups(assembly().files).map((group) => [group.label, group.files.map((file) => file.path)])).toEqual([
      ["The book as a PDF", ["book.pdf"]],
      ["One PDF per chapter, appendix and preface", ["pdf/01-ch-vocabulary.pdf"]],
      ["Chapter Markdown and Word", ["formats/ch-vocabulary.md", "formats/ch-vocabulary.docx"]],
      ["The book as LaTeX and Markdown", ["book.tex", "book.md"]],
      ["Chapter fragments", ["ch-vocabulary.tex"]],
    ]);
    expect(fileGroups([])).toEqual([]);
  });

  it("adds the sizes", () => {
    expect(totalSize(assembly().files)).toBe(4_300_000 + 90_000 + 900 + 12_000 + 1_200 + 300 + 5_000);
  });

  it("lists each step that ran with its mark, and its findings under it", () => {
    const lines = findings(assembly({ state: "failed" }, { units: "ok", pdf: "failed" }, { pdf: ["! Undefined control sequence."] }));
    expect(lines[0]).toBe("✔ Outline signed, every chapter accepted: 2 of 2 chapters accepted, author A. Author");
    expect(lines).toContain("⚠ Registry check: 2 finding(s); read 2 accepted unit(s), skipped 0");
    expect(lines).toContain("    [term] ch-vocabulary has no ## Glossary in scope.md");
    expect(lines).toContain("✗ Build the PDF and the index: 312 pages");
    expect(lines).toContain("    ! Undefined control sequence.");
    expect(lines.join("\n")).not.toContain("Split the PDF");
  });

  it("says the state in words when a step has no summary", () => {
    const bare = assembly();
    bare.steps[0]!.summary = "";
    expect(findings(bare)[0]).toBe("✔ Outline signed, every chapter accepted: done");
  });
});
