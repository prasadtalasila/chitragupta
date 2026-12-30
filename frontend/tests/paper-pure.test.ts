import { describe, expect, it } from "vitest";

import { Refusal } from "@/api/client";
import type { PaperPassage, PaperPayload } from "@/api/generated/api/paper";
import { CHARS, estimate, LINE, PAD } from "@/paper/estimate";
import { countOf, labelWord, lineOf, nameOf } from "@/paper/labels";
import { loadProblem, writeProblem } from "@/api/problems";
import { keep, step } from "@/lib/roving";
import { isShort, rowOf, shortCount, shownIndexes } from "@/paper/short";

function passage(text: string, label: string | null = "text", page: number | null = 1): PaperPassage {
  return { page, label, text, quotable: label !== null };
}

function payload(source: PaperPayload["source"], count: number): PaperPayload {
  const passages = Array.from({ length: count }, (_, index) => passage(`p${index}`));
  return { citekey: "sample_dt_overview_2024", title: null, status: "parsed", source, reason: null, passages };
}

describe("labels", () => {
  it.each([
    ["section_header", "Heading"],
    ["list_item", "List item"],
    ["table", "Table"],
    ["formula", "Formula"],
    ["title", "Title"],
    ["text", null],
    [null, null],
    ["caption", null],
  ])("names %s as %s", (label, word) => {
    expect(labelWord(label)).toBe(word);
  });

  it("names a passage's page and its label when it is not plain text", () => {
    expect(lineOf(passage("x", "section_header", 4))).toBe("Page 4 · Heading");
    expect(lineOf(passage("x", "text", 4))).toBe("Page 4");
    expect(lineOf(passage("x", null, 3))).toBe("Page 3");
    expect(lineOf(passage("x", "text", null))).toBe("Page unknown");
  });

  it("gives each passage an accessible name with its place and page", () => {
    expect(nameOf(passage("x", "text", 4), 11, 412, "docling")).toBe("Passage 12 of 412, page 4");
    expect(nameOf(passage("x", "text", null), 1, 3, "docling")).toBe("Passage 2 of 3");
    expect(nameOf(passage("x", null, 3), 2, 18, "pages")).toBe("Page 3 of 18");
  });

  it("counts passages for docling and pages for a paper read page by page", () => {
    expect(countOf(payload("docling", 412))).toBe("docling · 412 passages");
    expect(countOf(payload("docling", 1))).toBe("docling · 1 passage");
    expect(countOf(payload("pages", 18))).toBe("pages · 18 pages");
    expect(countOf(payload("pages", 1))).toBe("pages · 1 page");
    expect(countOf(payload(null, 0))).toBe("no passages");
  });
});

describe("estimate", () => {
  it.each([
    ["a short heading", passage("Definitions", "section_header"), 1],
    ["a paragraph longer than one line", passage("x".repeat(CHARS * 2 + 1)), 3],
    ["a table, one line per row", passage("| a |\n| - |\n| b |", "table"), 3],
    ["a formula", passage("E = mc^2", "formula"), 1],
    ["a whole page with blank lines", passage("one\n\nthree", null), 3],
    ["an empty text", passage(""), 1],
  ])("estimates %s from its lines and the label line", (_name, found, lines) => {
    expect(estimate(found)).toBe(PAD + LINE * (1 + lines));
  });
});

describe("roving", () => {
  it.each([
    ["ArrowDown", 0, 1],
    ["ArrowDown", 4, 4],
    ["ArrowUp", 0, 0],
    ["ArrowUp", 3, 2],
    ["Home", 3, 0],
    ["End", 1, 4],
    ["PageDown", 1, null],
  ])("moves %s from %i to %s in a list of five", (key, from, to) => {
    expect(step(key, from, 5)).toBe(to);
  });

  it("moves nowhere in an empty list", () => {
    expect(step("ArrowDown", 0, 0)).toBeNull();
  });

  it("keeps the focused and the selected passage rendered, in order, once each", () => {
    expect(keep([4, 5, 6], [40, 5, null], 50)).toEqual([4, 5, 6, 40]);
    expect(keep([0, 1], [99, -1], 2)).toEqual([0, 1]);
  });
});

describe("loadProblem", () => {
  it("shows the core's own words for a refusal", () => {
    const body = { reason: "not_found", message: "x is not in the corpus", exit_code: 1 } as const;
    expect(loadProblem(new Refusal("not_found", body.message, body), "paper")).toBe("x is not in the corpus");
  });

  it("is null, meaning offline, when the server does not answer", () => {
    expect(loadProblem(new Refusal("no answer"), "list")).toBeNull();
  });

  it.each([
    [new Refusal("no token"), "This page has no token. Open the URL printed in the terminal where you ran chitragupta webapp."],
    [new Refusal("401"), "The server refused this page (401). Open the URL printed in the terminal where you ran chitragupta webapp."],
    [new Refusal("shape", "/passages/0"), "The server sent a paper this page cannot read."],
    [new Refusal("422"), "The paper could not load (422)."],
    [new Refusal("500", "boom"), "The paper could not load (500: boom)."],
    [new Error("odd"), "The paper could not load (odd)."],
  ])("explains %s for a paper", (error, text) => {
    expect(loadProblem(error, "paper")).toBe(text);
  });

  it.each([
    [new Refusal("shape", "/rows/0"), "The server sent a list this page cannot read."],
    [new Refusal("422"), "The list could not load (422)."],
  ])("explains %s for the corpus list", (error, text) => {
    expect(loadProblem(error, "list")).toBe(text);
  });
});

describe("a request that was no read", () => {
  it.each([
    [new Refusal("500", "boom", null, true), "list", "The request failed (500: boom)."],
    [new Refusal("422", "", null, true), "file", "The request failed (422)."],
    [new Refusal("shape", "/", null, true), "list", "The server answered the request in a form this page cannot read."],
    [new Refusal("500", "", null, true), "Save", "The Save failed (500)."],
    [new Refusal("shape", "/", null, true), "Save", "The server answered the Save in a form this page cannot read."],
    [new Refusal("no answer"), "Save", "The server is not answering."],
  ] as const)("explains %s for a %s", (error, noun, text) => {
    expect(writeProblem(error, noun)).toBe(text);
  });
});

describe("short passages", () => {
  const paper: PaperPayload = {
    ...payload("docling", 0),
    passages: [passage("Intro", "section_header"), passage("Check for"), passage("  a  ", "text"), passage("Title", "title"), passage("x".repeat(60))],
  };

  it("counts characters without the surrounding space, and never calls a heading or title short", () => {
    expect(paper.passages.map((found) => isShort(found, 60))).toEqual([false, true, true, false, false]);
    expect(isShort(passage("x".repeat(59)), 60)).toBe(true);
    expect(isShort(passage("Check for"), 0)).toBe(false);
  });

  it("never calls an equation short", () => {
    expect(isShort(passage("E = mc^2", "formula"), 60)).toBe(false);
  });

  it("shows every passage of a Docling paper but the short ones it does not keep", () => {
    expect(shownIndexes(paper, 60, [])).toEqual([0, 3, 4]);
    expect(shownIndexes(paper, 60, [2, 2])).toEqual([0, 2, 3, 4]);
    expect(shortCount(paper, 60)).toBe(2);
  });

  it.each([
    ["no minimum yet", paper, null],
    ["a minimum of 0", paper, 0],
    ["a paper read from its pages", { ...paper, source: "pages" as const }, 60],
  ])("hides nothing with %s", (_name, found, min) => {
    expect(shownIndexes(found, min, [])).toEqual([0, 1, 2, 3, 4]);
    expect(shortCount(found, min)).toBe(0);
  });

  it.each([
    [[0, 3, 4], 0, 0],
    [[0, 3, 4], 1, 1],
    [[0, 3, 4], 3, 1],
    [[0, 3, 4], 4, 2],
    [[0, 3, 4], 9, 2],
    [[], 0, -1],
  ])("finds the row of %j at or after passage %i", (rows, index, row) => {
    expect(rowOf(rows, index)).toBe(row);
  });
});
