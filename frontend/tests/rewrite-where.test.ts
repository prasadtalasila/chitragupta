import { readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { cannotRewrite, spanOf, wordsIn } from "@/cards/rewrite/where";

interface Case {
  name: string;
  type: "md" | "tex";
  text: string;
  from: number;
  to: number;
  reason: string | null;
  words: number | null;
}

const { cases }: { cases: Case[] } = JSON.parse(readFileSync(path.resolve(__dirname, "..", "..", "tests", "fixtures", "rewrite_place_cases.json"), "utf8"));
const units = (text: string, characters: number) => [...text].slice(0, characters).join("").length;
const NAMED = cases.map((found) => [`${found.type}: ${found.name}`, found] as const);

describe("where the core would rewrite", () => {
  it.each(NAMED)("answers as the core does: %s", (_, { text, from, to, type, reason }) => {
    expect(cannotRewrite(text, units(text, from), units(text, to), type === "tex")).toBe(reason);
  });

  it.each(NAMED.filter(([, found]) => found.words !== null))("counts the core's words: %s", (_, { text, from, to, words }) => {
    expect(wordsIn(text.slice(units(text, from), units(text, to)))).toBe(words);
  });

  it("holds cases of both kinds", () => {
    expect(new Set(cases.map((found) => found.type))).toEqual(new Set(["md", "tex"]));
  });
});

describe("the span sent to the server", () => {
  it("counts lines from 1 and columns in characters, not UTF-16 units", () => {
    const text = "One.\nA \u{1F600} b \u{1F680} c\nlast";
    const at = text.indexOf("b");
    expect(spanOf(text, at, text.indexOf("c"))).toEqual({ from_line: 2, from_col: 4, to_line: 2, to_col: 8 });
    expect(spanOf(text, 0, text.length)).toEqual({ from_line: 1, from_col: 0, to_line: 3, to_col: 4 });
  });
});
