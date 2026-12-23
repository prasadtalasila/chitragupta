import { redo, undo } from "@codemirror/commands";
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { CitedSentence } from "@/api/generated/review/sources";

import data from "./cited-data.json";
import { cited, type Drawn, drawn, KNOWN } from "./cited-grid";
import { FACTORY, OVERVIEW, SYNC } from "./corpus-data";

const TEXT = `Twins drift [@${SYNC}]. Twins lag [@${SYNC}].\n\nTwins mirror [@${OVERVIEW}].\n`;
const PLACES = cited(TEXT, [`@${SYNC}`, SYNC, "first"], [`@${SYNC}`, SYNC, "second"], [`@${OVERVIEW}`, OVERVIEW, "third"]);
const LAG = TEXT.indexOf("Twins lag");
const SECOND = TEXT.lastIndexOf(`@${SYNC}`);

function read(text = TEXT, places = PLACES, mode: "markdown" | "latex" = "markdown"): Drawn {
  const made = drawn(text, mode);
  made.made.cite(places, KNOWN);
  return made;
}

function at({ made, on }: Drawn, text: string, into = 0) {
  const found = made.citedAt(...on(text, into));
  return found && [found.citekey, found.card];
}

afterEach(() => {
  document.body.innerHTML = "";
  vi.restoreAllMocks();
});

describe("the citekey under the pointer, and its Source card", () => {
  it("tells apart two sentences' citations of one key on one line", () => {
    const page = read();
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, "first"]);
    expect(at(page, "Twins lag [@s", 12)).toEqual([SYNC, "second"]);
    expect(at(page, "Twins lag")).toBeNull();
    expect(page.made.citedAt(5, -5)).toBeNull();
  });

  it("follows each key past lines typed above it, and through Undo and Redo", () => {
    const page = read();
    page.insert(0, `New twins [@${SYNC}].\n\n`);
    expect(at(page, "New twins [@", 11)).toEqual([SYNC, null]);
    expect(at(page, "Twins lag [@s", 12)).toEqual([SYNC, "second"]);
    undo(page.view);
    expect(at(page, "Twins lag [@s", 12)).toEqual([SYNC, "second"]);
    redo(page.view);
    expect(at(page, "Twins lag [@s", 12)).toEqual([SYNC, "second"]);
  });

  it("holds a place after an emoji, and one with its author left out", () => {
    const text = `🙂 𝒙 Twins [-@${SYNC}] hold.`;
    const page = read(text, cited(text, [`-@${SYNC}`, SYNC, "one"]));
    expect(at(page, `@${SYNC}`, SYNC.length)).toEqual([SYNC, "one"]);
    expect(at(page, "] hold")).toBeNull();
  });

  it("answers for every place the core sent of the shapes a draft can hold", () => {
    vi.spyOn(Range.prototype, "getClientRects").mockReturnValue([new DOMRect(0, 0, 1e5, 1e5)] as unknown as DOMRectList);
    for (const [name, mode] of [["shapes.md", "markdown"], ["shapes.tex", "latex"]] as const) {
      const text = readFileSync(`../tests/fixtures/cited/${name}`, "utf8");
      const [, sentences] = Object.entries(data as Record<string, CitedSentence[]>).find(([path]) => path.endsWith(name))!;
      const page = read(text, sentences, mode);
      const lines = text.split("\n");
      const keys = sentences.flatMap((sentence) => sentence.citekeys);
      const found = keys.map(({ citekey, places }) => places.map((place) => {
        const column = [...lines[place.line - 1]!].slice(0, place.to_col - 1).join("").length;
        const start = lines.slice(0, place.line - 1).join("\n").length + (place.line > 1 ? 1 : 0);
        const [x, y] = page.on(text.slice(start), column);
        return [citekey, page.made.citedAt(x, y)?.card];
      }));
      expect(found).toEqual(keys.map(({ citekey, card, places }) => places.map(() => [citekey, card])));
    }
  });

  it("keeps no place the text on disk does not hold as the core said", () => {
    const page = read(TEXT, cited(TEXT, ["Twins drift", SYNC, "wrong"], [`@${SYNC}`, OVERVIEW, "wrong"]));
    expect(at(page, `@${SYNC}`)).toBeNull();
  });
});

describe("a key that is edited, typed or pasted", () => {
  it.each([
    ["changed into another key of the ledger", SYNC, FACTORY, FACTORY],
    ["extended at its end", `${SYNC}]. Twins lag`, `${SYNC}b]. Twins lag`, null],
    ["cut short", `${SYNC}]. Twins lag`, `${SYNC.slice(0, -1)}]. Twins lag`, null],
    ["typed against at its front", "drift [@", "drift [a@", null],
    ["escaped", "drift [@", "drift [\\@", null],
  ])("is no longer its card's when %s", (_how, from, to, citekey) => {
    const page = read();
    page.replace(from, to);
    expect(at(page, "@s", 1)).toEqual(citekey && [citekey, null]);
    expect(at(page, "Twins lag [@s", 12)).toEqual([SYNC, "second"]);
  });

  it("is known by its new name when a character typed or taken away makes it one", () => {
    const longer = `${SYNC}b`;
    const page = drawn(TEXT);
    page.made.cite(PLACES, new Set([...KNOWN, longer]));
    const end = TEXT.indexOf(SYNC) + SYNC.length;
    page.insert(end, "b");
    expect(at(page, `@${longer}`)).toEqual([longer, null]);
    page.remove(end, end + 1);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, "first"]);

    const text = `Twins [@${longer}].`;
    const shorter = drawn(text);
    shorter.made.cite(cited(text, [`@${longer}`, longer, "one"]), KNOWN);
    shorter.remove(text.indexOf("b]"), text.indexOf("]"));
    expect(at(shorter, `@${SYNC}`)).toEqual([SYNC, null]);
  });

  it("gets its card back from Undo, however much of it was deleted, and loses it to Redo", () => {
    const page = read();
    page.remove(LAG, TEXT.indexOf("\n"));
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, "first"]);
    undo(page.view);
    expect(at(page, "Twins lag [@s", 12)).toEqual([SYNC, "second"]);
    redo(page.view);
    undo(page.view);
    page.remove(SECOND, SECOND + 1);
    page.remove(SECOND, SECOND + 1);
    page.insert(0, "New. ");
    undo(page.view);
    undo(page.view);
    undo(page.view);
    expect(page.made.text()).toBe(TEXT);
    expect(at(page, "Twins lag [@s", 12)).toEqual([SYNC, "second"]);
  });

  it("is a typed key when it is retyped, or cut and pasted elsewhere", () => {
    const page = read();
    page.remove(SECOND, SECOND + SYNC.length + 1);
    page.insert(SECOND, `@${SYNC}`);
    expect(at(page, "Twins lag [@s", 12)).toEqual([SYNC, null]);
    const moved = `Twins mirror [@${OVERVIEW}].\n`;
    page.replace(moved, "");
    page.insert(0, moved);
    expect(at(page, `@${OVERVIEW}`)).toEqual([OVERVIEW, null]);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, "first"]);
  });

  it("gives a retyped key no card when it lands where another sentence's was", () => {
    const page = read();
    page.remove(TEXT.indexOf(`@${SYNC}`) + 4, SECOND + 4);
    expect(page.made.text()).toContain(`Twins drift [@${SYNC}].\n`);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, null]);
  });
});
