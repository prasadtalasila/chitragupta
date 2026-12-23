import { describe, expect, it } from "vitest";

import { missing, outlineFolds } from "@/outline/folds";

import { INTEROP, OVERVIEW } from "./corpus-data";

const TEXT = [
  "# Survey",
  "",
  "picks:",
  "- not in a section",
  "## 1. First",
  "brief: one",
  "",
  "QUERIES:",
  "",
  "- a query",
  "",
  "picks:",
  `- \`${OVERVIEW}\`, p. 1: One.`,
  "- not a pick",
  `- \`${INTEROP}\`, p. ?: Two.`,
  "",
  "### Inner",
  "claim: two",
  "<!-- picks:",
  "## hidden",
  "-->",
  "<!-- one line -->",
  "picks:",
  "",
  "## 2. Second",
  "picks:",
  `- \`${OVERVIEW}\`, p. 2: Three.`,
  "brief: after",
  "more",
].join("\n");

describe("the outline's folds", () => {
  it("ends a heading before the next of its level, at its last line with text", () => {
    expect(outlineFolds(TEXT).headings.map(({ text, line, last }) => [text, line, last])).toEqual([
      ["1. First", 5, 23],
      ["Inner", 17, 23],
      ["2. Second", 25, 29],
    ]);
  });

  it("finds each labelled list outside comments, its last line and its picks, and leaves an empty one out", () => {
    expect(outlineFolds(TEXT).lists).toEqual([
      { kind: "queries", section: "1. First", line: 8, last: 10, picks: [] },
      { kind: "picks", section: "1. First", line: 12, last: 15, picks: [{ line: 13, citekey: OVERVIEW }, { line: 15, citekey: INTEROP }] },
      { kind: "picks", section: "2. Second", line: 26, last: 27, picks: [{ line: 27, citekey: OVERVIEW }] },
    ]);
  });

  it("counts no pick as missing until the ledger is read", () => {
    expect(missing([OVERVIEW, INTEROP], null)).toBe(0);
    expect(missing([OVERVIEW, INTEROP], new Set([OVERVIEW]))).toBe(1);
  });
});
