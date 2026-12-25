import { describe, expect, it } from "vitest";

import { acceptedLines, agendaWord, chapterGroups, chapterWord, contractLines, count, gateWord, label, nextLine, ready, relative, shown, writeRequest } from "@/book/chapters";

import { stepsEntry } from "./steps-data";
import { acceptedMany, tablePipeline } from "./book-data";

const groups = () => chapterGroups(tablePipeline());
const lines = () => groups().flatMap((group) => group.chapters);
const line = (id: string) => lines().find((found) => found.id === id)!;

describe("the chapters table's rows", () => {
  it("groups the chapters by part in outline order and numbers them, lettering the appendices", () => {
    expect(groups().map((group) => [group.id, group.accepted, group.chapters.map((found) => found.number)])).toEqual([
      ["part-what", 0, ["1", "2"]],
      ["part-honest", 1, ["3", "4"]],
      ["appendices", 0, ["A"]],
      ["front", 1, [""]],
    ]);
    expect(line("ch-math")).toMatchObject({ units: ["ch-math"], draft: "content/drafts/twin-basics/ch-math.md" });
  });

  it("names a chapter by its number and title, or by its title alone", () => {
    expect(label(line("ch-staleness"))).toBe("2 Staleness");
    expect(label(line("ch-intro"))).toBe("Introduction");
    expect([chapterWord(1), chapterWord(2)]).toEqual(["1 chapter", "2 chapters"]);
  });

  it("filters by what needs action, what is stale and what is accepted", () => {
    expect(["all", "needs", "stale", "accepted"].map((filter) => count(groups(), filter as "all"))).toEqual([6, 4, 1, 2]);
    expect(shown(line("ch-drift"), "needs")).toBe(true);
    expect(shown(line("ch-sync"), "needs")).toBe(false);
    expect(nextLine(groups())?.id).toBe("ch-vocabulary");
    expect(nextLine(chapterGroups(tablePipeline(["ch-sync"])))).toBeNull();
  });

  it("says the gate and the agenda from the chapter's steps, and a dash for a chapter not written", () => {
    const entry = stepsEntry();
    expect([gateWord(line("ch-math"), entry), agendaWord(line("ch-math"), entry)]).toEqual(["FAIL", "2"]);
    expect([gateWord(line("ch-math"), stepsEntry({ gate: { path: "p", ok: true, citations: 1, unknown: [], outside: null, said: "The one citation is in your corpus." }, agenda: null })), agendaWord(line("ch-math"), stepsEntry({ agenda: null }))]).toEqual(["OK", "–"]);
    expect(gateWord(line("ch-math"), stepsEntry({ gate: null, gate_problem: "No ledger." }))).toBe("unknown");
    expect(gateWord(line("ch-math"), null)).toBe("…");
    expect([gateWord(line("ch-drift"), entry), agendaWord(line("ch-drift"), entry)]).toEqual(["–", "–"]);
  });

  it("offers a drafted or stale chapter for a bulk accept unless its gate is known to refuse it", () => {
    const failing = stepsEntry();
    const passing = stepsEntry({ gate: { path: "p", ok: true, citations: 1, unknown: [], outside: null, said: "The one citation is in your corpus." } });
    expect([ready(line("ch-math"), failing), ready(line("ch-math"), passing), ready(line("ch-math"), null), ready(line("ch-staleness"), passing)]).toEqual([false, true, true, true]);
    expect([ready(line("ch-sync"), passing), ready(line("ch-drift"), passing)]).toEqual([false, false]);
  });
});

describe("the chapters table's words", () => {
  it("names the book's files relative to the book", () => {
    const book = "content/drafts/twin-basics";
    expect(relative(`the citation gate refuses ${book}/ch-a.md, so. \`spec align ${book}\` lists it.`, book)).toBe("the citation gate refuses ch-a.md, so. `spec align twin-basics` lists it.");
  });

  it("says each unit accepted at its digest or refused with its reason, by the chapter's name", () => {
    const done = acceptedMany([{ unit: "ch-staleness" }, { unit: "ch-math", reason: "no draft at content/drafts/twin-basics/ch-math.md." }, { unit: "other" }]).payload;
    expect(acceptedLines(done as never, lines(), "content/drafts/twin-basics")).toEqual([
      "Accepted 2 of 3.",
      "✔ 2 Staleness accepted at digest d-ch-staleness.",
      "✗ A The Mathematics refused: no draft at ch-math.md.",
      "✔ other accepted at digest d-other.",
    ]);
  });

  it("prints a unit's contract without its path, and writes the agent's request from it", () => {
    const contract = { title: "Vocabulary", unit: "ch-vocabulary", ancestor_titles: ["Part I", "Twins"], draft: "content/drafts/twin-basics/ch-vocabulary.md", sources: [], input_digest: "c0ffee", signed_off: false, brief: "Brief." } as never;
    expect(contractLines(contract)).toEqual(["Vocabulary", "In: Part I > Twins", "Draft: ch-vocabulary.md", "Sources: none", "Input digest: c0ffee", "Outline: not signed off", "", "Brief."]);
    expect(contractLines({ ...(contract as object), sources: ["a", "b"], signed_off: true } as never)).toContain("Sources: a, b");
    expect(writeRequest(contract)).toBe("Write “Vocabulary” (unit ch-vocabulary) in content/drafts/twin-basics/ch-vocabulary.md. Its brief from the outline:\n\nBrief.");
  });
});
