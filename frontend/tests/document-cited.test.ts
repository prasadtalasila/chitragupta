import { readFileSync } from "node:fs";
import path from "node:path";

import { Text } from "@codemirror/state";
import { EditorView } from "@codemirror/view";
import { afterEach, describe, expect, it } from "vitest";

import type { CitedSentence } from "@/api/generated/review/sources";
import { type At, cardAt, placeOf } from "@/document/cited";
import { createRenderer, type ReadContext, renderMarkdown } from "@/document/render";
import { createTexView } from "@/document/tex";
import { texCites } from "@/document/texCites";

import data from "./cited-data.json"; // written by tests/fixtures/cited/make_web_data.py
import { OVERVIEW, SYNC } from "./corpus-data";

const SENTENCES = data as Record<string, CitedSentence[]>;
const SPAN = { from_line: 1, from_col: 0, to_line: 1, to_col: 1 };
const HOSTED: ReadContext = { titles: {}, unknown: new Set(), figures: {}, bare: true };

function sentence(citekey: string, card: string, ...places: [number, number, number][]): CitedSentence {
  return { span: SPAN, citekeys: [{ citekey, card, places: places.map(([line, from_col, to_col]) => ({ line, from_col, to_col })) }] };
}

function markdown(source: string, context = HOSTED): HTMLElement {
  const root = document.createElement("div");
  root.innerHTML = renderMarkdown(createRenderer(), source, context).html;
  return root;
}

function tex(source: string): HTMLElement {
  const root = document.body.appendChild(document.createElement("div"));
  createTexView(root, source, HOSTED, undefined);
  const all = document.createElement("div");
  for (const set of EditorView.findFromDOM(root)!.state.facet(EditorView.decorations)) {
    if (typeof set === "function") continue;
    for (const cursor = set.iter(); cursor.value; cursor.next()) if (cursor.value.spec.widget) all.append(cursor.value.spec.widget.toDOM());
  }
  return all;
}

function chips(root: HTMLElement): (string | undefined)[][] {
  return [...root.querySelectorAll<HTMLElement>(".draft-cite")].map((chip) => [chip.dataset.citekey, chip.dataset.at]);
}

afterEach(() => (document.body.innerHTML = ""));

describe("cardAt", () => {
  const sentences = [sentence(SYNC, "first", [3, 5, 10]), sentence(SYNC, "second", [3, 20, 25], [4, 0, 5]), sentence(OVERVIEW, "other", [3, 12, 16])];

  it.each<[string, string, At, string | null]>([
    ["the place at its first column", SYNC, { line: 3, column: 5 }, "first"],
    ["the place at its last column", SYNC, { line: 3, column: 9 }, "first"],
    ["the second sentence on the line", SYNC, { line: 3, column: 20 }, "second"],
    ["nothing past a place's end with two cards on the line", SYNC, { line: 3, column: 10 }, null],
    ["nothing for a column in no place, though the line has one card", SYNC, { line: 4, column: 30 }, null],
    ["the line's one card with no column", SYNC, { line: 4, column: null }, "second"],
    ["nothing for two cards with no column", SYNC, { line: 3, column: null }, null],
    ["nothing for two cards on several lines", SYNC, { line: 3, column: null, toLine: 4 }, null],
    ["the one card on several lines", OVERVIEW, { line: 1, column: null, toLine: 4 }, "other"],
    ["nothing on a line with none", SYNC, { line: 9, column: null }, null],
    ["nothing for another key's column", "sample_ml_anomaly_2023", { line: 3, column: 5 }, null],
  ])("gives %s", (_, citekey, at, card) => {
    expect(cardAt(sentences, citekey, at)).toBe(card);
  });
});

describe("a chip's place in Markdown", () => {
  const S = `[@${SYNC}]`;
  const long = `${S}. Then ${S}.`;
  const second = long.lastIndexOf("@");
  it.each([
    ["a wrapped paragraph", `Twins\ndrift ${S}\nand ${S}.`, ["2:7", "3:5"]],
    ["a citation wrapped inside its brackets", `Twins [@${SYNC};\n@${SYNC}]`, ["1:7", "2:0"]],
    ["an indented continuation line", `- Twins\n      drift ${S}.`, ["2:13"]],
    ["a paragraph's own indent", `  Twins ${S}\n   and ${S}.`, ["1:9", "2:8"]],
    ["a blockquote", `> Twins\n> > drift ${S}.`, ["2:11"]],
    ["a list item", `1. - Twins ${S}.`, ["1:12"]],
    ["a heading, attribute dropped", `## Twins ${S} {#here} ##`, ["1:10"]],
    ["an underlined heading", `Twins\n${S}\n===`, ["2:1"]],
    ["a second sentence on the line", long, ["1:1", `1:${second}`]],
    ["cells with the same text", `| a | b |\n|---|---|\n| ${S} | ${S} |`, ["3:3", `3:${SYNC.length + 9}`]],
    ["cells after an empty one, unfenced", `a | b\n---|---\n${S} | x ${S}\n | ${S}`, ["3:1", `3:${SYNC.length + 9}`, "4:4"]],
    ["cells from an escaped bar on", `| a | b | c |\n|--|--|--|\n| ${S} | \\| ${S} | ${S} |`, ["3:3", "3", "3"]],
    ["a caption", `<!-- figure: figures/loop -->\nThe loop ${S}\nand on.`, ["2-3"]],
    ["a line that starts with an emoji", `🙂 ${S}`, ["1:3"]],
    ["emphasis and a link", `*Twins ${S}* [on ${S}](https://example.org)`, ["1:8", `1:${SYNC.length + 17}`]],
    ["a tab the parser took part of", `- Twins\n\n\tdrift\u0000 ${S}`, ["3:9"]],
    ["a heading whose last line was its attribute", `Twins\ndrift ${S}\n{#here}\n===`, ["1-3"]],
  ])("counts %s", (_, source, at) => {
    expect(chips(markdown(source)).map(([, place]) => place)).toEqual(at);
  });

  it("gives the line alone when its text is no longer the draft's", () => {
    const md = createRenderer();
    md.core.ruler.before("inline", "changed", (state) => state.tokens.forEach((token) => (token.content = token.content.replace("drift", "DRIFT"))));
    const root = document.createElement("div");
    root.innerHTML = renderMarkdown(md, `Twins\ndrift ${S}\nlag ${S}`, HOSTED).html;
    expect(chips(root)).toEqual([[SYNC, "2"], [SYNC, "3:5"]]);
  });

  it("draws a bare @key as a chip, and leaves an email address alone", () => {
    const root = markdown(`As @${SYNC}. Mail me@example.org, é@${SYNC}, 𝐀@${SYNC}, \\@${SYNC}, \`@${SYNC}\` or @ all; (-@${OVERVIEW}) [on @${SYNC}](https://example.org) [@${SYNC} open.`);
    expect(chips(root).map(([key]) => key)).toEqual([SYNC, OVERVIEW, SYNC, SYNC]);
    expect(root.textContent).toContain("me@example.org");
    expect(root.querySelector("a .draft-cite")).not.toBeNull();
    expect(chips(markdown(`@${SYNC}`))).toEqual([[SYNC, "1:0"]]);
    expect(chips(markdown(`@${SYNC}`, { ...HOSTED, bare: false }))).toEqual([]);
    expect(markdown(`# On @${SYNC}`).querySelector("h1")?.dataset.anchor).toBe(`on-${SYNC}`);
  });
});

describe("a key that is no citation", () => {
  const cited = `Twins drift [@${SYNC}].`;

  it("gets no card from a counted one with the same key on its line", () => {
    const root = markdown(`${cited} Mail [x\\@${SYNC}] now.`);
    const from = cited.indexOf("@");
    const sentences = [sentence(SYNC, "first", [1, from, from + SYNC.length + 1])];
    expect(chips(root).map(([key, at]) => cardAt(sentences, key!, placeOf(at!)))).toEqual(["first", null]);
  });

  it.each([
    ["alone", `[\`@${SYNC}\`]`, []],
    ["among words", `[the \`@${SYNC}\` key]`, []],
    ["beside a citation", `[see \`@${SYNC}\`; @${OVERVIEW}]`, [OVERVIEW]],
  ])("is code in brackets, %s, under a host", (_, source, keys) => {
    const root = markdown(`${cited} See ${source}.`);
    expect(chips(root).map(([key]) => key)).toEqual([SYNC, ...keys]);
    expect(root.querySelector("code")?.textContent).toBe(`@${SYNC}`);
  });

  it("is still a chip in code in brackets with no host", () => {
    const root = markdown(`See [the \`@${SYNC}\` key].`, { ...HOSTED, bare: undefined });
    expect(chips(root).map(([key]) => key)).toEqual([SYNC]);
    expect(root.querySelector("code")).toBeNull();
    expect(root.textContent).toContain("[the `");
  });

  it.each([
    ["one full stop", ".", 0],
    ["two", "..", 0],
    ["an ellipsis", "...", 1],
    ["four", "....", 0],
    ["an escaped full stop", "\\.", 1],
    ["an escaped backslash and a full stop", "\\\\.", 0],
  ])("follows %s by the core's rule", (_, before, count) => {
    expect(chips(markdown(`Twins hold${before}@${SYNC} here`))).toHaveLength(count);
  });
});

describe("a chip's place in LaTeX", () => {
  it("is its key's own, and a key in a comment or a listing has none", () => {
    const lines = [`🙂 \\citep{${SYNC},`, `  ${OVERVIEW}} \\url{a%20b} \\citet{${SYNC}} 5\\% \\cite{${SYNC}} % \\cite{${SYNC}}`, "\\begin{verbatim}", `\\cite{${SYNC}}`, "\\end{verbatim}", `\\verb|\\cite{${SYNC}}|`];
    const column = (nth: number) => lines[1]!.split(SYNC).slice(0, nth + 1).join(SYNC).length;
    expect(chips(tex(lines.join("\n")))).toEqual([
      [SYNC, "1:9"],
      [OVERVIEW, "2:2"],
      [SYNC, `2:${column(0)}`],
      [SYNC, `2:${column(1)}`],
      [SYNC, undefined],
      [SYNC, undefined],
      [SYNC, undefined],
    ]);
  });
});

describe("every chip of the sample drafts", () => {
  it.each(Object.keys(SENTENCES))("finds the core's card in %s", (name) => {
    const source = readFileSync(path.resolve(__dirname, "../..", name), "utf8");
    const sentences = SENTENCES[name]!;
    const wanted = sentences
      .flatMap(({ citekeys }) => citekeys.flatMap(({ citekey, card, places }) => places.map(({ line, from_col }) => ({ citekey, card, line, from_col }))))
      .sort((a, b) => a.line - b.line || a.from_col - b.from_col)
      .map(({ citekey, card }) => [citekey, card]);
    const latex = name.endsWith(".tex");
    const drawn = chips(latex ? tex(source) : markdown(source)).filter(([, at]) => at !== undefined);
    const found = latex ? texCites(Text.of(source.split("\n"))).map(({ citekey, at }) => [citekey, at]) : drawn;
    expect(found).toEqual(expect.arrayContaining(drawn));
    expect(drawn.length).toBeGreaterThan(0);
    expect(found.map(([citekey, at]) => [citekey, cardAt(sentences, citekey!, placeOf(at!))])).toEqual(wanted);
  });
});
