// @vitest-environment node
import { describe, expect, it } from "vitest";

import { anchorOf, assertClean, convert, linkedDocuments, problemsIn } from "../build/help-markdown";

const AT = "https://github.com/prasadtalasila/chitragupta/blob/v1.2.3/";

const SLUGS = new Map([
  ["docs/GUIDE.md", "guide"],
  ["docs/book/OUTLINE.md", "book-outline"],
  ["README.md", "readme"],
  ["docs/SECURITY.md", "security"],
  ["SOUL.md", "soul"],
]);

const MAIN = "https://github.com/prasadtalasila/chitragupta/blob/main/";

function html(source: string, path = "docs/GUIDE.md", slug = "guide") {
  return convert(source, { path, slug, slugs: SLUGS, version: "1.2.3" });
}

const FIXTURE = [
  "# 🧭 A guide",
  "",
  "| Name | Count |",
  "| --- | ---: |",
  "| a | 1 |",
  "",
  "<!-- diagram: flow-chart -->",
  "```mermaid",
  "flowchart LR",
  "```",
  "",
  "![A plant](images/plant.png)",
  "",
  "See [the outline](book/OUTLINE.md#-the-plan), [home](../README.md) and [a site](https://example.org/x).",
].join("\n");

describe("convert", () => {
  it("turns a fixture doc into a fragment the page's policy admits", () => {
    const { html: out, assets } = html(FIXTURE);
    expect(out).toContain('<h1 id="help--a-guide">🧭 A guide</h1>');
    expect(out).toContain('<div class="help-table" tabindex="0" role="region" aria-label="Table"><table>');
    expect(out).toContain('<th class="align-right">Count</th>');
    expect(out).toContain('<td class="align-right">1</td>');
    expect(out).not.toContain("style=");
    expect(out).toContain('<img src="help/docs/diagrams/svg/flow-chart.svg" alt="Diagram: flow chart">');
    expect(out).not.toContain("flowchart LR");
    expect(out).toContain('<img src="help/docs/images/plant.png" alt="A plant">');
    expect(out).toContain('<a href="#/?help=book-outline" data-help="book-outline" data-at="-the-plan">the outline</a>');
    expect(out).toContain('<a href="#/?help=readme" data-help="readme">home</a>');
    expect(out).toContain('<a href="https://example.org/x" target="_blank" rel="noopener noreferrer">a site</a>');
    expect(assets).toEqual(["docs/diagrams/svg/flow-chart.svg", "docs/images/plant.png"]);
    expect(problemsIn(out)).toEqual([]);
  });

  it("keeps a link within the page in the sheet", () => {
    expect(html("[up](#-a-guide)").html).toContain('<a href="#/?help=guide" data-help="guide" data-at="-a-guide">up</a>');
  });

  it("sends a link to a file that is not a document to the installed version's tag on GitHub, in a new tab", () => {
    const out = html(`[the tool](/scripts/x.py#L2) and [the config](${MAIN}pyproject.toml#L3)`).html;
    expect(out).toContain(`<a href="${AT}scripts/x.py#L2" target="_blank" rel="noopener noreferrer">the tool</a>`);
    expect(out).toContain(`<a href="${AT}pyproject.toml#L3" target="_blank" rel="noopener noreferrer">the config</a>`);
    expect(out).not.toContain("blob/main/");
  });

  it("opens a link to any document in the repository in the sheet, written relative or in full", () => {
    const { html: out, anchors } = html(
      `[policy](SECURITY.md#local), [soul](/SOUL.md), [std](${MAIN}docs/SECURITY.md#-the-rules) and [old](https://github.com/prasadtalasila/chitragupta/blob/v7.0.0/SOUL.md)`,
    );
    expect(out).toContain('<a href="#/?help=security" data-help="security" data-at="local">policy</a>');
    expect(out).toContain('<a href="#/?help=soul" data-help="soul">soul</a>');
    expect(out).toContain('<a href="#/?help=security" data-help="security" data-at="-the-rules">std</a>');
    expect(out).toContain('<a href="#/?help=soul" data-help="soul">old</a>');
    expect(anchors).toEqual([
      { from: "docs/GUIDE.md", slug: "security", at: "local" },
      { from: "docs/GUIDE.md", slug: "security", at: "-the-rules" },
    ]);
  });

  it("refuses a link to a document the build has no page for, never falling back to GitHub", () => {
    expect(() => html("[x](NOTES.md)")).toThrow("docs/GUIDE.md links to docs/NOTES.md, a document Help has no page for");
  });

  it("sends a link to a plan, a bench document or an example output to the installed version's tag, in a new tab", () => {
    const { html: out, anchors } = html(
      [
        "[plan](../plans/1337-paper-pane.md#s4)",
        "[results](/bench/RESULTS.md)",
        `[bench](${MAIN}bench/README.md#runs)`,
        "[draft](examples/sample-project/content/drafts/dt-overview/survey.md)",
        "[codex](examples/codex/content/drafts/dt-survey.md)",
        `[opencode](${MAIN}docs/examples/opencode/content/rendered/dt-survey.md)`,
      ].join(" "),
    );
    for (const [text, file] of [
      ["plan", "plans/1337-paper-pane.md#s4"],
      ["results", "bench/RESULTS.md"],
      ["bench", "bench/README.md#runs"],
      ["draft", "docs/examples/sample-project/content/drafts/dt-overview/survey.md"],
      ["codex", "docs/examples/codex/content/drafts/dt-survey.md"],
      ["opencode", "docs/examples/opencode/content/rendered/dt-survey.md"],
    ]) {
      expect(out).toContain(`<a href="${AT}${file}" target="_blank" rel="noopener noreferrer">${text}</a>`);
    }
    expect(out).not.toContain("data-help");
    expect(anchors).toEqual([]);
  });

  it("leaves a full link to another branch's file, an issue or another repository as written", () => {
    const links = [
      "https://github.com/prasadtalasila/chitragupta/blob/mainline/x.py",
      "https://github.com/prasadtalasila/chitragupta/issues/1",
      "https://github.com/someone/else/blob/main/x.md",
    ];
    const out = html(links.map((link, index) => `[l${index}](${link})`).join(" ")).html;
    for (const link of links) expect(out).toContain(`<a href="${link}" target="_blank"`);
  });

  it("shows an outside image as a link to it, since the policy loads images from this server only", () => {
    const { html: out, assets } = html("![badge](https://img.example.org/b.svg) ![](//cdn.example.org/c.png)");
    expect(out).toContain('<a href="https://img.example.org/b.svg" target="_blank" rel="noopener noreferrer">badge</a>');
    expect(out).toContain('<a href="//cdn.example.org/c.png" target="_blank" rel="noopener noreferrer">//cdn.example.org/c.png</a>');
    expect(out).not.toContain("<img");
    expect(assets).toEqual([]);
  });

  it("keeps the text of raw HTML and drops its markup and comments", () => {
    const out = html('<p align="center">\n<b>Turns</b> a <i>bibliography</i>\n<!-- note -->\n</p>\n\nA <kbd>key</kbd>.').html;
    expect(out).toContain("<p>Turns a bibliography</p>");
    expect(out).toContain("<p>A key.</p>");
    expect(out).not.toContain("align");
    expect(out).not.toContain("note");
    expect(html("<!-- markdownlint-disable MD033 -->").html).toBe("");
  });

  it("escapes what raw HTML says as text", () => {
    expect(html('<div>\n5 &lt; 6 and <script>alert("x")</script>\n</div>').html).not.toContain("<script");
  });

  it("shows a mermaid fence with no diagram comment, and any other fence, as code", () => {
    const out = html("```mermaid\nflowchart LR\n```\n\n<!-- diagram: lone -->\n\n```sh\nls\n```").html;
    expect(out).toContain('<pre tabindex="0"><code class="language-mermaid">flowchart LR\n</code></pre>');
    expect(out).toContain('<pre tabindex="0"><code class="language-sh">ls\n</code></pre>');
    expect(out).not.toContain("<img");
  });

  it("lets the keyboard reach a block of code that scrolls sideways", () => {
    expect(html("    indented").html).toBe('<pre tabindex="0"><code>indented\n</code></pre>\n');
  });

  it("leaves a column with no alignment unclassed and gives each repeated heading its own id", () => {
    const out = html("| a | b |\n| :-- | :-: |\n| 1 | 2 |\n\n## Same\n\n## Same\n\n## `code` here").html;
    expect(out).toContain('<th class="align-left">a</th>');
    expect(out).toContain('<th class="align-center">b</th>');
    expect(out).toContain('<h2 id="help-same">Same</h2>');
    expect(out).toContain('<h2 id="help-same-1">Same</h2>');
    expect(out).toContain('<h2 id="help-code-here">');
    expect(html("| a |\n| --- |\n| 1 |").html).toContain("<th>a</th>");
  });

  it("refuses an image that points outside the repository", () => {
    expect(() => html("![x](../../outside.png)")).toThrow("../outside.png points outside the repository");
  });
});

describe("linkedDocuments", () => {
  it("lists each document in the repository a page links to, once, relative or in full", () => {
    const markdown = `[a](SECURITY.md#x) [b](../SOUL.md) [c](${MAIN}docs/RAG.md) [d](SECURITY.md) [e](x.py) [f](#here) [g](https://example.org/y.md) ![h](i.md)`;
    expect(linkedDocuments(markdown, "docs/GUIDE.md")).toEqual(["docs/SECURITY.md", "SOUL.md", "docs/RAG.md"]);
  });

  it("leaves out plans, bench documents, example outputs and the communication model, and keeps an example's hand-written guide", () => {
    const markdown = [
      "[a](../plans/README.md)",
      `[b](${MAIN}bench/RESULTS.md)`,
      "[c](/bench/README.md)",
      "[d](examples/sample-project/content/specs/twin-basics/spec.md)",
      "[e](examples/codex/content/drafts/dt-survey.md)",
      "[f](examples/opencode/content/drafts/dt-survey.md)",
      "[g](examples/dossiers/survey/scope.md)",
      "[h](examples/codex/README.md)",
      "[i](../planset/README.md)",
      "[j](communication-model/COMMUNICATION-MODEL.md)",
      "[k](communication-model/technical-repertoire/README.md)",
    ].join(" ");
    expect(linkedDocuments(markdown, "docs/GUIDE.md")).toEqual([
      "docs/examples/dossiers/survey/scope.md",
      "docs/examples/codex/README.md",
      "planset/README.md",
    ]);
  });
});

describe("anchorOf", () => {
  it.each([
    ["🧪 Development process: agile, test-driven", "-development-process-agile-test-driven"],
    ["Q1. How Safari is checked", "q1-how-safari-is-checked"],
    ["Über `code_name`", "über-code_name"],
  ])("gives %s GitHub's anchor %s", (text, anchor) => {
    expect(anchorOf(text)).toBe(anchor);
  });
});

describe("problemsIn", () => {
  it.each([
    ['<p style="color:red">x</p>', "a style attribute"],
    ["<script>alert(1)</script>", "a <script> element"],
    ['<a href="#" onclick="go()">x</a>', "an onclick attribute"],
    ['<img src="/help/x.png" alt="">', "src /help/x.png is not relative"],
    ["<img src='https://example.org/x.png'>", "src https://example.org/x.png is not relative"],
    ["<img src=//example.org/x.png>", "src //example.org/x.png is not relative"],
    ['<img src="data:image/png;base64,AA">', "src data:image/png;base64,AA is not relative"],
    ['<IFRAME src="help/x.html"></IFRAME>', "a <iframe> element"],
  ])("finds %s", (fragment, problem) => {
    expect(problemsIn(fragment)).toEqual([problem]);
  });

  it("reads text that only mentions markup as text", () => {
    expect(problemsIn('<p>&lt;script&gt; and style="x" onclick=</p><img src="help/a.png" alt="b">')).toEqual([]);
  });
});

describe("assertClean", () => {
  it("names the fragment and every problem it holds", () => {
    expect(() => assertClean("guide", '<p style="x" onload="y">')).toThrow(
      "help/guide.html: a style attribute; an onload attribute",
    );
    expect(() => assertClean("guide", "<p>fine</p>")).not.toThrow();
  });
});
