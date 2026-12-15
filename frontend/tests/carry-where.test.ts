import { afterEach, describe, expect, it } from "vitest";

import { blocksOf, headings, readLines, sectionAt, splitLines, touched } from "@/carry/where";

const TEXT = ["# Title", "", "## One ##", "", "Para one", "goes on.", "", "```", "# not a heading", "", "```", "", "<!-- figure: figures/a -->", "Caption.", "", "## Two", "", "![x](y.png) and text"].join("\n");

function rendered(html: string): HTMLElement {
  const root = document.createElement("div");
  root.innerHTML = html;
  document.body.append(root);
  return root;
}

function range(start: Node, startOffset: number, end: Node, endOffset: number): Range {
  const found = document.createRange();
  found.setStart(start, startOffset);
  found.setEnd(end, endOffset);
  return found;
}

afterEach(() => (document.body.innerHTML = ""));

describe("what a carry selects", () => {
  it("reads headings as the core does: none inside a fence, and a closing run of # dropped", () => {
    expect([...headings(TEXT)]).toEqual([
      [1, "Title"],
      [3, "One"],
      [16, "Two"],
    ]);
  });

  it("names the section holding a line, and none above the first heading", () => {
    expect(sectionAt(TEXT, 9)).toEqual({ kind: "section", value: "One" });
    expect(sectionAt(TEXT, 16)).toEqual({ kind: "section", value: "Two" });
    expect(sectionAt("Intro\n\n## A\n", 1)).toBeNull();
    expect(blocksOf({ first: 3, last: 9 })).toEqual({ kind: "blocks", value: "3-9" });
  });

  it("splits lines as Python's str.splitlines does, the core's own count", () => {
    expect(splitLines("a\fb\u2028c\u2029d\x85e\rf\x1cg\x1dh\x1ei\vj\r\nk\n")).toEqual(["a", "b", "c", "d", "e", "f", "g", "h", "i", "j", "k"]);
    expect(splitLines("a\n\n")).toEqual(["a", ""]);
    expect(splitLines("")).toEqual([]);
    expect([...headings("# A\f## B\r## C")]).toEqual([
      [1, "A"],
      [2, "B"],
      [3, "C"],
    ]);
    expect(touched("a\u2028\u2028<!-- figure: figures/a -->", { first: 3, last: 3 })).toEqual({ blocks: 1, figures: 1 });
  });

  it("names a section whose heading is not unique by its lines, its subsections included", () => {
    const twice = ["# T", "", "## Notes", "", "x", "", "## Other", "", "### Notes", "", "y", "", "## Last", "", "z", "", "## Notes", "w"].join("\n");
    expect(sectionAt(twice, 5)).toEqual({ kind: "blocks", value: "3-6" });
    expect(sectionAt(twice, 11)).toEqual({ kind: "blocks", value: "9-12" });
    expect(sectionAt(twice, 18)).toEqual({ kind: "blocks", value: "17-18" });
    expect(sectionAt(twice, 8)).toEqual({ kind: "section", value: "Other" });
  });

  it("counts the blocks lines touch, a fence one block, and those holding a figure or an image", () => {
    expect(touched(TEXT, { first: 6, last: 13 })).toEqual({ blocks: 3, figures: 1 });
    expect(touched(TEXT, { first: 16, last: 18 })).toEqual({ blocks: 2, figures: 1 });
    expect(touched(TEXT, { first: 2, last: 2 })).toEqual({ blocks: 0, figures: 0 });
  });

  it("maps a selection in the rendered blocks to their source lines, a block with no line snapped by its neighbours", () => {
    const root = rendered('<h2 data-line="3">One</h2><p data-line="5">Para <em>one</em></p><figure>F</figure><p data-line="16">Two</p>');
    const [heading, para, figure, last] = [...root.children];
    expect(readLines(root, range(para!.querySelector("em")!.firstChild!, 1, last!.firstChild!, 2), 18)).toEqual({ first: 5, last: 16 });
    expect(readLines(root, range(figure!.firstChild!, 0, figure!.firstChild!, 1), 18)).toEqual({ first: 5, last: 15 });
    expect(readLines(root, range(root, 0, root, 2), 18)).toEqual({ first: 3, last: 5 });
    expect(readLines(root, range(heading!.firstChild!, 2, heading!.firstChild!, 1), 18)).toEqual({ first: 3, last: 3 });
  });

  it("snaps a lineless block at either end of the pane to the draft's first or last line", () => {
    const root = rendered("<figure>A</figure><figure>B</figure>");
    expect(readLines(root, range(root.children[0]!.firstChild!, 0, root.children[1]!.firstChild!, 1), 9)).toEqual({ first: 1, last: 9 });
  });

  it("passes over neighbours that have no line either", () => {
    const root = rendered('<p data-line="2">A</p><figure>B</figure><figure>C</figure><p data-line="9">D</p>');
    const [, first, second] = [...root.children];
    expect(readLines(root, range(second!.firstChild!, 0, second!.firstChild!, 1), 12)).toEqual({ first: 2, last: 8 });
    expect(readLines(root, range(first!.firstChild!, 0, first!.firstChild!, 1), 12)).toEqual({ first: 2, last: 8 });
    expect(readLines(root, range(root, 4, root, 4), 12)).toBeNull();
  });

  it("reads nothing from a selection outside the pane, or one that ends on a bare text node", () => {
    const before = rendered("<p>Before</p>");
    const root = rendered('<p data-line="1">In</p>');
    const after = rendered("<p>After</p>");
    expect(readLines(root, range(before.firstChild!.firstChild!, 0, root.firstChild!.firstChild!, 1), 3)).toBeNull();
    expect(readLines(root, range(root.firstChild!.firstChild!, 0, after.firstChild!.firstChild!, 1), 3)).toBeNull();
    root.append(document.createTextNode("loose"));
    expect(readLines(root, range(root.lastChild!, 0, root.lastChild!, 2), 3)).toBeNull();
    expect(readLines(root, range(root.firstChild!.firstChild!, 0, root.lastChild!, 2), 3)).toBeNull();
  });
});
