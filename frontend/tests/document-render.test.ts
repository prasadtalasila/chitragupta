import { describe, expect, it } from "vitest";

import { mathml } from "@/document/math";
import { chip, createRenderer, escapeHtml, type Figure, type ReadContext, renderMarkdown, twinOf } from "@/document/render";
import { createTexView } from "@/document/tex";

import { FACTORY, OVERVIEW, SYNC } from "./corpus-data";

const md = createRenderer();

function context(figures: Record<string, Figure> = {}, titles: Record<string, string> = {}, unknown: string[] = []): ReadContext {
  return { titles, unknown: new Set(unknown), figures };
}

function html(source: string, read: ReadContext = context()): string {
  return renderMarkdown(md, source, read).html;
}

function dom(source: string, read: ReadContext = context()): HTMLElement {
  const root = document.createElement("div");
  root.innerHTML = html(source, read);
  return root;
}

describe("headings", () => {
  it.each([
    ["# A", "H1", "2"],
    ["## B", "H2", "3"],
    ["##### E", "H5", "6"],
    ["###### F", "H6", "6"],
  ])("announces %j one level below the screen's own heading", (source, tag, level) => {
    const heading = dom(source).firstElementChild!;
    expect([heading.tagName, heading.getAttribute("aria-level")]).toEqual([tag, level]);
  });

  it("announces them lower still under a heading of the page", () => {
    const levels = [...dom("## B\n\n###### F\n", { ...context(), lower: 1 }).children].map((found) => found.getAttribute("aria-level"));
    expect(levels).toEqual(["4", "6"]);
  });
});

describe("math", () => {
  it("draws TeX as MathML, with no style attribute even on an error", () => {
    expect(mathml("x^2", false)).toContain("<math");
    expect(mathml("x^2", false)).not.toContain('display="block"');
    expect(mathml("a", true)).toContain('display="block"');
    expect(mathml("\\frac{", false)).toContain("katex-error");
    expect(mathml("\\frac{", false)).not.toContain("style=");
  });

  it.each([
    ["Text $x^2$ here.", 1],
    ["Costs $5 and $6 each.", 0],
    ["A $ spaced$ dollar.", 0],
    ["An open $dollar.", 0],
    ["Escaped \\$x\\$ dollars.", 0],
    ["Then $x$5 is no math.", 0],
    ["Two $$ dollars inline.", 0],
    ["An escaped close $a\\$b$ here.", 1],
    ["Ends in $x$", 1],
    ["Ends in $", 0],
    ["A $x $ closed after a space.", 0],
    ["Pandoc reads \\(s = t\\) as an escaped bracket.", 0],
    ["Pandoc reads \\[x\\] as an escaped bracket.", 0],
  ])("reads Pandoc's inline dollars in %j", (source, count) => {
    expect(dom(source).querySelectorAll("math").length).toBe(count);
  });

  it("reads a display block on one line, across lines, unterminated, and one that ends a paragraph", () => {
    const root = dom("$$a = b$$\n\n$$\nc = d\n$$\n\nText\n$$e$$\n\n$$ f\ng");
    const blocks = [...root.querySelectorAll<HTMLElement>(".draft-math")];
    expect(blocks.map((found) => found.dataset.line)).toEqual(["1", "3", "8", "10"]);
    expect(blocks[1]!.querySelector("annotation")?.textContent).toBe("c = d");
    expect(blocks[3]!.querySelector("annotation")?.textContent).toBe("f\ng");
  });
});

describe("the Read renderer", () => {
  it("escapes text, and names a figure's twin", () => {
    expect(escapeHtml(`<a href="x">&</a>`)).toBe("&lt;a href=&quot;x&quot;&gt;&amp;&lt;/a&gt;");
    expect(twinOf("figures/loop.tex")).toBe("figures/loop.txt");
    expect(twinOf("figures/loop")).toBe("figures/loop.txt");
  });

  it("turns a citation into focusable chips with the ledger's title, a key alone, and the gate's unknown mark", () => {
    const root = dom(`As shown [@${OVERVIEW}; see @${SYNC}, p. 3] and [@${FACTORY}].`, context({}, { [OVERVIEW]: "Digital Twins" }, [SYNC]));
    const chips = [...root.querySelectorAll<HTMLElement>(".draft-cite")];
    expect(chips.map((found) => found.dataset.citekey)).toEqual([OVERVIEW, SYNC, FACTORY]);
    expect(chips[0]!.querySelector("button")?.textContent).toBe(`${OVERVIEW}, Digital Twins`);
    expect(chips[0]!.querySelector(".draft-cite-tip")?.textContent).toBe("Digital Twins");
    expect(chips[1]!.hasAttribute("data-unknown")).toBe(true);
    expect(chips[1]!.querySelector("button")?.textContent).toBe(`${SYNC}, not a parsed paper in your corpus`);
    expect(chips[2]!.querySelector(".draft-cite-tip")?.textContent).toBe(FACTORY);
    expect(root.textContent).toContain("; see ");
    expect(root.textContent).toContain(", p. 3]");
  });

  it.each([
    ["a footnote", "Text[^1].\n\n[^1]: Note."],
    ["a link", `[mail @${OVERVIEW}](https://example.org)`],
    ["no key", "[a bracket]"],
    ["a nested bracket", `[a [b] @${OVERVIEW}]`],
    ["a lone at", "[at @ all]"],
    ["no close", `[@${OVERVIEW} open`],
  ])("leaves %s as it is", (_, source) => {
    expect(dom(source).querySelector(".draft-cite")).toBeNull();
  });

  it("reads a citation and a comment inside a link's text", () => {
    const root = dom(`[[@${OVERVIEW}] <!-- c -->](https://example.org)`);
    expect(root.querySelector("a .draft-cite")?.getAttribute("data-citekey")).toBe(OVERVIEW);
    expect(root.querySelector("a")?.textContent).toBe(`[${OVERVIEW}${OVERVIEW}] `);
    expect(dom("[the $x$ link](https://example.org)").querySelector("a math")).not.toBeNull();
  });

  it("hides the author's comments, inline and as blocks, and keeps an unclosed one as text", () => {
    const root = dom("Before <!-- figureref: loop --> after <!-- open\n\n<!--\nA note\nover lines -->\n\nKept.\n\n<!-- never closed\nstill hidden");
    expect(root.textContent).toContain("Before  after <!-- open");
    expect(root.textContent).not.toContain("A note");
    expect(root.textContent).toContain("Kept.");
    expect(root.textContent).not.toContain("never closed");
  });

  it("draws a figure marker's twin and caption, a caption alone, waits for one, and ends a paragraph at one", () => {
    const figures: Record<string, Figure> = { "figures/loop.txt": { kind: "text", text: "+--+" }, "figures/gone.txt": { kind: "absent" } };
    const source = "Text\n<!-- figure: figures/loop -->\nThe *loop*.\n\n<!-- figure: figures/gone -->\nGone.\n\n<!-- figure: figures/wait -->";
    const rendered = renderMarkdown(md, source, context(figures));
    const root = document.createElement("div");
    root.innerHTML = rendered.html;
    const shown = [...root.querySelectorAll<HTMLElement>("figure")];
    expect(shown.map((found) => found.dataset.line)).toEqual(["2", "5", "8"]);
    expect(shown[0]!.querySelector("pre")?.textContent).toBe("+--+");
    expect(shown[0]!.querySelector("figcaption em")?.textContent).toBe("loop");
    expect(shown[1]!.querySelector("pre")).toBeNull();
    expect(shown[1]!.textContent).toBe("Gone.");
    expect(shown[2]!.querySelector("figcaption")).toBeNull();
    expect(shown[2]!.textContent).toBe("Loading the figure…");
    expect(rendered.wanted).toEqual(["figures/wait.txt"]);
  });

  it("draws an image, its twin, or its caption and file name, and asks for what it lacks", () => {
    const figures: Record<string, Figure> = {
      "figures/a.png": { kind: "image", url: "data:image/png;base64,AA==" },
      "figures/b.svg": { kind: "absent" },
      "figures/t.txt": { kind: "text", text: "<ascii>" },
    };
    const source = "![A plot](figures/a.png) ![B](figures/b.svg) ![C](figures/c.jpg) ![T](figures/t.tex) ![U](figures/u.tex) ![P](figures/p.pdf) ![E](figures/e.eps) ![W](https://example.org/w.png) ![R](/root.png) ![D](../up.png)";
    const rendered = renderMarkdown(md, source, context(figures));
    const root = document.createElement("div");
    root.innerHTML = rendered.html;
    const image = root.querySelector("img")!;
    expect([image.getAttribute("src"), image.getAttribute("alt")]).toEqual(["data:image/png;base64,AA==", "A plot"]);
    const files = [...root.querySelectorAll(".draft-figure-file")].map((found) => found.textContent);
    expect(files).toEqual(["B b.svg", "Loading the figure…C c.jpg", "<ascii>T", "Loading the figure…U", "P p.pdf", "E e.eps", "W https://example.org/w.png", "R /root.png", "D ../up.png"]);
    expect(rendered.wanted).toEqual(["figures/c.jpg", "figures/u.txt"]);
  });

  it("puts a table in a box that scrolls and Tab reaches, inside the block that carries its line", () => {
    const drawn = html("One.\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n");
    expect(drawn).toContain('<div data-line="3"><div class="help-table" tabindex="0" role="region" aria-label="Table"><table>');
    expect(drawn).toContain("</table></div></div>");
  });

  it("marks each block with its first line, aligns table cells by class, and holds no style attribute", () => {
    const root = dom(`# Title\n\n| a | b | c |\n|:-|-:|:-:|\n| 1 | 2 | 3 |\n\n| x |\n|---|\n| y |\n\n- one\n- two\n\n\`\`\`\ncode\n\`\`\`\n\n$x$ and $$\\color{red}{y}$$`);
    expect(root.querySelector("h1")?.dataset.line).toBe("1");
    expect([...root.querySelectorAll("th")].map((found) => found.className)).toEqual(["align-left", "align-right", "align-center", ""]);
    expect(root.querySelector("ul")?.dataset.line).toBe("11");
    expect(root.querySelector<HTMLElement>(":scope > pre")?.dataset.line).toBe("14");
    expect(root.querySelector<HTMLElement>("pre > code")?.dataset.line).toBeUndefined();
    expect(dom("    indented\n").querySelector<HTMLElement>(":scope > pre")?.dataset.line).toBe("1");
    expect(root.querySelector("[style]")).toBeNull();
    expect(html("<b>raw</b>")).toContain("&lt;b&gt;");
  });

  it("keeps an image's alt text as written, replacement patterns and all", () => {
    const root = dom("![Costs $& and $' and $$ more](figures/a.png)", context({ "figures/a.png": { kind: "image", url: "data:image/png;base64,AA==" } }));
    expect(root.querySelector("img")?.getAttribute("alt")).toBe("Costs $& and $' and $$ more");
    expect(root.querySelector("img")?.getAttribute("src")).toBe("data:image/png;base64,AA==");
  });

  it("opens an outside link in a new tab with no opener or referrer, and keeps an in-app link in place", () => {
    const root = dom("[out](https://example.org/x) [mail](mailto:a@b.c) [in](#/draft/content/drafts/x.md) [here](#top)");
    const links = [...root.querySelectorAll("a")].map((found) => [found.getAttribute("href"), found.getAttribute("target"), found.getAttribute("rel")]);
    expect(links).toEqual([
      ["https://example.org/x", "_blank", "noopener noreferrer"],
      ["mailto:a@b.c", "_blank", "noopener noreferrer"],
      ["#/draft/content/drafts/x.md", null, null],
      ["#top", null, null],
    ]);
  });

  it("gives each heading pandoc's identifier, or the one its attribute names, and drops the attribute from the text", () => {
    const root = dom(
      "# Methods\n\n## The *Twin's* `sync`, 2.0!\n\n## Methods\n\n### Results {#found .wide}\n\n# 1. Intro\n\n# 42\n\n# Mesures Clés\n\n> # Quoted",
    );
    expect([...root.querySelectorAll<HTMLElement>("h1, h2, h3")].map((found) => [found.textContent, found.dataset.anchor])).toEqual([
      ["Methods", "methods"],
      ["The Twin's sync, 2.0!", "the-twins-sync-2.0"],
      ["Methods", "methods-1"],
      ["Results", "found"],
      ["1. Intro", "intro"],
      ["42", "section"],
      ["Mesures Clés", "mesures-clés"],
      ["Quoted", "quoted"],
    ]);
    expect(root.querySelector("[id]")).toBeNull();
  });

  it("builds the same chip for the TeX view", () => {
    expect(chip(OVERVIEW, context())).toContain(`data-citekey="${OVERVIEW}"`);
  });
});

describe("a bracketed citation's keys, by pandoc's grammar", () => {
  it("chips a key with letters past ASCII whole, and keeps its unknown mark", () => {
    const root = dom("Text [@KEY_Müller; @KEY_b].\n", context({}, {}, ["KEY_Müller"]));
    expect([...root.querySelectorAll("[data-citekey]")].map((found) => found.getAttribute("data-citekey"))).toEqual(["KEY_Müller", "KEY_b"]);
    expect(root.querySelector('[data-citekey="KEY_Müller"]')!.hasAttribute("data-unknown")).toBe(true);
    expect(root.querySelector('[data-citekey="KEY_Müller"] .sr-only')!.textContent).toBe(", not a parsed paper in your corpus");
  });

  it("reads a bracket whose first key starts with such a letter as a citation", () => {
    const root = dom("Text [@Über_KEY, p. 3].\n");
    expect(root.querySelector("[data-citekey]")?.getAttribute("data-citekey")).toBe("Über_KEY");
  });
});

describe("the TeX view's math", () => {
  it("draws \\(…\\) inline as the LaTeX reader does, and leaves an escaped or doubled backslash alone", () => {
    const parent = document.body.appendChild(document.createElement("div"));
    const text = ["Let \\(s = t_r - t_w\\) hold.", "Break \\\\[2pt] and \\\\(no\\\\) then \\\\\\(z\\).", "\\\\[3pt] \\[ e \\]"].join("\n");
    const view = createTexView(parent, text, { titles: {}, unknown: new Set(), figures: {} }, undefined);
    const inline = [...parent.querySelectorAll(".draft-tex-inline math")].map((found) => found.querySelector("annotation")?.textContent);
    expect(inline).toEqual(["s = t_r - t_w", "z"]);
    expect([...parent.querySelectorAll("div.draft-math annotation")].map((found) => found.textContent)).toEqual(["e"]);
    expect(parent.textContent).toContain("\\\\[2pt] and \\\\(no\\\\)");
    expect(parent.querySelector(".draft-tex-inline [style], .draft-math [style]")).toBeNull();
    view.destroy();
  });
});
