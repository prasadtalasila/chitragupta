import { undo } from "@codemirror/commands";
import { Text } from "@codemirror/state";
import { EditorView } from "@codemirror/view";
import { afterEach, describe, expect, it } from "vitest";

import { createEditor } from "@/editor/codemirror";
import { rewrap } from "@/editor/rewrap";

import { SYNC } from "./corpus-data";
import { spanOf } from "./sources-data";

const RECT = { x: 0, y: 0, top: 0, left: 0, right: 0, bottom: 0, width: 0, height: 0, toJSON: () => ({}) };
Range.prototype.getClientRects = () => [] as unknown as DOMRectList;
Range.prototype.getBoundingClientRect = () => RECT as DOMRect;

function applied(text: string, quote: string, insert: string, tex = false): string {
  const from = text.indexOf(quote);
  const doc = Text.of(text.split("\n"));
  const made = rewrap(doc, from, from + quote.length, insert, tex);
  const changes = [{ from, to: from + quote.length, insert: made.insert }, ...made.breaks].sort((one, other) => other.from - one.from);
  return changes.reduce((held, one) => held.slice(0, one.from) + one.insert + held.slice(one.to), text);
}

const rows = (...lines: string[]) => lines.join("\n");
const words = (text: string) => text.split(/\s+/);

const PROSE = rows("One two three four five", "six seven. Eight nine ten", "eleven twelve. Thirteen", "fourteen.");

describe("an accepted suggestion in a wrapped paragraph", () => {
  it("wraps at the length of the paragraph's longest line before the change", () => {
    expect(applied(rows("Short.", "", PROSE, "", "A much longer paragraph than that one, on one line."), "Eight nine ten\neleven twelve.", "A sentence that is now rather longer than it was.")).toBe(
      rows("Short.", "", "One two three four five", "six seven. A sentence", "that is now rather longer", "than it was. Thirteen", "fourteen.", "", "A much longer paragraph than that one, on one line."),
    );
  });

  it("counts a character outside the basic plane once, as the draft's own wrapping does", () => {
    expect(applied(rows("😀😀😀😀 aa", "old b"), "old", "xx yy")).toBe(rows("😀😀😀😀 aa", "xx yy b"));
    expect(applied(rows("😀😀😀😀 aa", "old b"), "old", "xx yyy")).toBe(rows("😀😀😀😀 aa", "xx yyy", "b"));
  });

  it("breaks before the suggestion when its first word no longer fits", () => {
    expect(applied(rows("aaaa bbbb x.", "cc"), "x.", "dddddd e.")).toBe(rows("aaaa bbbb", "dddddd e. cc"));
  });

  it("pulls words up when the suggestion is shorter, and stops where the lines meet again", () => {
    const text = rows("One two three four five six.", "Seven", "eight nine ten eleven.", "Twelve.", "Thirteen.");
    expect(applied(text, "two three four", "2")).toBe(rows("One 2 five six. Seven eight", "nine ten eleven. Twelve.", "Thirteen."));
    expect(applied(text, "two", "2")).toBe(rows("One 2 three four five six.", "Seven", "eight nine ten eleven.", "Twelve.", "Thirteen."));
  });

  it("leaves a one-line paragraph on one line", () => {
    const text = rows("Short.", "", "A line. Another.", "", "Short.");
    expect(applied(text, "Another.", "A sentence longer than the line it is put in.")).toBe(text.replace("Another.", "A sentence longer than the line it is put in."));
  });

  it("changes only spaces and line breaks", () => {
    const insert = "Something of quite another length.";
    const now = applied(PROSE, "Eight nine ten\neleven twelve.", insert);
    expect(words(now)).toEqual(words(PROSE.replace("Eight nine ten\neleven twelve.", insert)));
    const at = PROSE.indexOf("Eight");
    const made = rewrap(Text.of(PROSE.split("\n")), at, at + "Eight nine ten\neleven twelve.".length, insert);
    expect(made.insert).toHaveLength(insert.length);
    expect(made.breaks.length).toBeGreaterThan(0);
    for (const one of made.breaks) expect([one.to - one.from, one.insert.length, one.insert.trim()]).toEqual([1, 1, ""]);
  });

  it("keeps the line breaks of a text that has its own", () => {
    expect(applied(PROSE, "six seven.", "**Point:** \nmine.")).toBe(PROSE.replace("six seven.", "**Point:** \nmine."));
  });

  it.each([
    ["a citation", "[@sample_one; @sample_two, p. 4]"],
    ["a citation in the text", "@sample_one [p. 4 and 5]"],
    ["inline maths", "$a + b + c + d$"],
    ["bracketed maths", "\\(a + b + c\\)"],
    ["a link", "[the words of it](https://a.org (b c))"],
    ["an image", '![a b c d](x.png "a title")'],
    ["inline code", "`` a ` b c d ``"],
    ["a comment", "<!-- a b c d e -->"],
    ["a tag", '<span title="a b c d">'],
    ["an escaped space", "Fig.\\ 3\\ and\\ so"],
  ])("never breaks inside %s", (_, whole) => {
    for (let size = 1; size < 30; size += 1) {
      const now = applied(rows("One two three four five.", "Six old seven eight.", "Nine."), "old", `${"x ".repeat(size)}${whole} so`);
      expect(now).toContain(whole);
      expect(now.split("\n").length).toBeGreaterThan(2);
    }
  });

  it.each([
    ["a citation", "\\citep[see][p. 4]{sample_one, sample_two}"],
    ["maths", "$a + b + \\$ c + d$"],
    ["bracketed maths", "\\(a + b + c\\)"],
    ["a link", "\\href{https://a.org}{the words of it}"],
    ["inline code", "\\verb|a b c d|"],
    ["typewriter code", "\\texttt{a b c d}"],
  ])("never breaks inside %s in LaTeX", (_, whole) => {
    for (let size = 1; size < 30; size += 1) {
      expect(applied(rows("One two three four five.", "Six old seven eight.", "Nine."), "old", `${"x ".repeat(size)}${whole} so`, true)).toContain(whole);
    }
  });

  it("keeps a break that already stands inside a citation", () => {
    const text = rows("One two three four five", "old [@sample_one;", "@sample_two] and more on.");
    expect(applied(text, "old", "2 3 4 5 6")).toBe(rows("One two three four five", "2 3 4 5 6 [@sample_one;", "@sample_two] and more on."));
  });

  it.each(["-", "+", "*", "#", "##", "1.", "12)", "a.", "(a)", "|", "=", "--", ">", "[x]:", ":::"])("starts no line with %s", (marker) => {
    for (let size = 1; size < 16; size += 1) {
      const now = applied(rows("One two three four five.", "Six old seven eight."), "old", `${"x ".repeat(size)}${marker} y`);
      expect(now.split("\n").some((line) => line.startsWith(marker))).toBe(false);
    }
  });

  it("breaks before any word in LaTeX, where none is a marker", () => {
    expect(applied(rows("aaaa bbbb x", "cc"), "x", "c - d", true)).toBe(rows("aaaa bbbb c", "- d cc"));
  });

  it("keeps a list item's or quote's indent and marker", () => {
    const item = rows("- One.", "- Two three four five", "  six old seven eight.", "- Nine.");
    expect(applied(item, "old", "a longer thing in here")).toBe(rows("- One.", "- Two three four five", "  six a longer thing", "  in here seven eight.", "- Nine."));
    expect(applied(item, "Two three", "2")).toBe(rows("- One.", "- 2 four five six old", "  seven eight.", "- Nine."));
    const quoted = rows("> One two three four five.", "> Six old. Seven eight", "> nine.", "", "Ten.");
    expect(applied(quoted, "Six old.", "A longer thing in here now.")).toBe(rows("> One two three four five.", "> A longer thing in here", "> now. Seven eight", "> nine.", "", "Ten."));
  });

  it("moves no quote marker into or out of the sentences after the suggestion", () => {
    const quoted = rows("> One old. Two three four five.", "> Six seven.");
    expect(applied(quoted, "One old.", "One that is long.")).toBe(rows("> One that is long.", "> Two three four five.", "> Six seven."));
    expect(applied(quoted, "One old.", "1.")).toBe(rows("> 1. Two three four five.", "> Six seven."));
    expect(applied(rows("> One two three.", "> Six old."), "Six old.", "Six and seven more.")).toBe(rows("> One two three.", "> Six and seven", "> more."));
  });

  it("does not leave a list marker alone on its line", () => {
    expect(applied(rows("- old", "  six"), "old", "elevens and")).toBe(rows("- elevens", "  and", "  six"));
  });

  it.each([
    ["a heading", rows("Above it all.", "## One old two", "Below.")],
    ["an underlined heading", rows("One two three", "old four", "========")],
    ["a table", rows("| a | b |", "|---|---|", "| old | c |", "| d | e |")],
    ["a table with no edges", rows("a|b", "-|-", "old|c", "d|e")],
    ["a plain table", rows("---- ----", "old  b", "c    d", "---- ----")],
    ["fenced code", rows("```", "one two", "old three", "```")],
    ["displayed maths", rows("$$", "a + b", "old + c", "$$")],
    ["displayed maths on a line of prose", rows("So $$a + old$$ is", "one two three")],
  ])("leaves %s alone", (_, text) => {
    const insert = "a much longer thing than the one that was there";
    expect(applied(text, "old", insert)).toBe(text.replace("old", insert));
  });

  it.each([
    ["displayed maths", rows("\\begin{align}", "a &= b \\\\", "old &= c", "\\end{align}")],
    ["a table", rows("\\begin{tabular}{ll}", "a & b \\\\", "old & c \\\\", "\\end{tabular}")],
    ["a heading", rows("Above it all.", "\\section{One old two}", "Below.")],
    ["a comment", rows("Above it all.", "% one old two", "Below.")],
  ])("leaves %s alone in LaTeX", (_, text) => {
    const insert = "a much longer thing than the one that was there";
    expect(applied(text, "old", insert, true)).toBe(text.replace("old", insert));
  });

  it.each(["", "# Head", "- item", "1. item", "```", "| a | b |", "$$", "> quoted", "::: note"])("ends the paragraph at %j", (after) => {
    const text = rows("One two three four.", "Five old.", after, "Six");
    expect(applied(text, "old.", "5.")).toBe(text.replace("old.", "5."));
    expect(applied(text, "One two three", "1")).toBe(rows("1 four. Five old.", after, "Six"));
  });

  it("changes nothing around words that run over two paragraphs", () => {
    const text = rows("One two", "three.", "", "Four.");
    expect(applied(text, "three.\n\nFour.", "a longer thing than any")).toBe(rows("One two", "a longer thing than any"));
  });

  it("keeps a hard line break", () => {
    expect(applied(rows("One two three four  ", "five\\", "six"), "One two", "1")).toBe(rows("1 three four  ", "five\\", "six"));
  });

  it("never lets a LaTeX comment swallow words, or gives its words to the text", () => {
    const text = rows("One old two three % a note of some words", "four five", "six");
    expect(applied(text, "old", "1", true)).toBe(rows("One 1 two three % a note of some words", "four five", "six"));
    expect(applied(text, "old", "a thing of more words in it now ok", true)).toBe(rows("One a thing of more words in it now ok", "two three % a note of some words", "four five", "six"));
    expect(applied(rows("One 50\\% old two", "four"), "old", "o", true)).toBe(rows("One 50\\% o two", "four"));
  });

  it("wraps LaTeX prose between quotes as any other, and an item under its own", () => {
    expect(applied(rows("\\item One ``two'' three", "  old ``four'' five."), "old", "a longer thing here", true)).toBe(rows("\\item One ``two'' three", "  a longer thing here", "  ``four'' five."));
  });
});

const TWO = `A twin keeps its state in step [@${SYNC}].`;
const NEXT = "Factories schedule their maintenance with annealers that run every night.";
const NEXT_WRAPPED = NEXT.replace("their ", "their\n");
const DRAFT = rows("Digital twins mirror a physical asset and all of its parts.", TWO, NEXT_WRAPPED, "The end.");
const LONG = `A twin keeps its state in step with the asset it mirrors, within a second [@${SYNC}].`;

function editor(text = DRAFT) {
  const parent = document.createElement("div");
  document.body.append(parent);
  const made = createEditor(parent, text, "markdown", undefined, () => undefined);
  const view = EditorView.findFromDOM(parent.querySelector(".cm-editor") as HTMLElement)!;
  made.track("Feedback", [{ id: "p", line: 2, span: spanOf(TWO, text) }]);
  return { made, view };
}

describe("the sentences tracked in a paragraph that is wrapped again", () => {
  afterEach(() => {
    document.body.innerHTML = "";
  });

  const others = () => [
    { id: "before", line: 1, span: spanOf(DRAFT.split("\n")[0]!, DRAFT) },
    { id: "next", line: 3, span: spanOf(NEXT_WRAPPED, DRAFT) },
  ];

  it("keep their words, and are not edited", () => {
    const { made } = editor();
    made.track("Sources", others());
    expect(made.replaceClaim("Feedback", "p", TWO, LONG)).toBe(true);
    expect(made.text().split("\n").every((line) => line.length <= DRAFT.split("\n")[0]!.length)).toBe(true);
    const next = made.claim("Sources", "next")!;
    expect(next).not.toBe(NEXT_WRAPPED);
    expect(next).toContain("\n");
    expect(words(next)).toEqual(words(NEXT));
    expect(made.reads("Sources", "next", NEXT)).toBe(true);
    expect(["before", "next"].map((id) => made.unsaved("Sources", id))).toEqual([false, false]);
    made.track("Sources", others());
    expect(["before", "next"].map((id) => made.unsaved("Sources", id))).toEqual([false, false]);
    expect(made.replaceClaim("Sources", "next", NEXT_WRAPPED, "It ends.")).toBe(true);
  });

  it("hold the suggestion as it was put in, and one Undo takes it all back", () => {
    const { made, view } = editor();
    made.replaceClaim("Feedback", "p", TWO, LONG);
    expect(made.claim("Feedback", "p")).toContain("\n");
    expect(words(made.claim("Feedback", "p")!)).toEqual(words(LONG));
    expect([made.reads("Feedback", "p", LONG), made.unsaved("Feedback", "p")]).toEqual([true, true]);
    undo(view);
    expect(made.text()).toBe(DRAFT);
    expect(made.claim("Feedback", "p")).toBe(TWO);
  });

  it("hold the suggestion alone when a break goes before it", () => {
    const text = rows("- aaaa bbbb x.", "  cc");
    const { made } = editor(rows("Intro.", text));
    made.track("Feedback", [{ id: "p", line: 2, span: { from_line: 2, from_col: 12, to_line: 2, to_col: 14 } }]);
    made.replaceClaim("Feedback", "p", "x.", "dddddd e.");
    expect(made.text()).toBe(rows("Intro.", "- aaaa bbbb", "  dddddd e. cc"));
    expect(made.claim("Feedback", "p")).toBe("dddddd e.");
  });
});
