import { ESLint } from "eslint";
import { afterEach, describe, expect, it } from "vitest";

import { patchChildren } from "@/document/patch";
import { createRenderer, renderMarkdown } from "@/document/render";
import { createTexView } from "@/document/tex";

const HOSTILE_MD = [
  '<img src=x onerror="alert(1)"> <script>alert(2)</script> <iframe src="javascript:alert(3)"></iframe>',
  "",
  "[a link](javascript:alert(4)) and ![an image](javascript:alert(5))",
  "",
  '[@KEY_a"><img src=x onerror=alert(6)>] and @KEY_b"onmouseover="alert(7)',
  "",
  '<!-- figure: figures/a"onload="alert(8).png -->',
  "",
  "$$\\href{javascript:alert(9)}{x}$$ and $\\htmlStyle{color:red}{y}$",
  "",
  "<style>body { display: none }</style><svg onload=alert(10)></svg>",
].join("\n");

const HOSTILE_TEX = [
  "\\section{A <img src=x onerror=alert(11)>}",
  "Text \\citep{KEY_a\"><img src=x onerror=alert(12)>} and <script>alert(13)</script>.",
  "\\[ \\href{javascript:alert(14)}{x} \\] and $\\htmlStyle{color:red}{y}$",
].join("\n");

const CONTEXT = { titles: { KEY_a: '"><img src=x onerror=alert(15)>' }, unknown: new Set<string>(), figures: {} };

function unsafe(root: Element): string[] {
  const found: string[] = [];
  for (const element of root.querySelectorAll("*")) {
    if (["SCRIPT", "IFRAME", "STYLE", "OBJECT", "EMBED", "IMG"].includes(element.tagName.toUpperCase())) found.push(element.tagName);
    for (const { name, value } of element.attributes) {
      if (name.startsWith("on") || name === "style" || /^\s*javascript:/i.test(value)) found.push(`${element.tagName} ${name}`);
    }
  }
  return found;
}

afterEach(() => (document.body.innerHTML = ""));

describe("the page's two HTML sinks, given a draft written to inject", () => {
  it("draws Read's blocks with no element, handler, style or script URL from the draft", () => {
    const root = document.body.appendChild(document.createElement("div"));
    patchChildren(root, new Map(), renderMarkdown(createRenderer(), HOSTILE_MD, { ...CONTEXT, bare: true }).html);
    expect(root.textContent).toContain("<script>alert(2)</script>");
    expect(unsafe(root)).toEqual([]);
  });

  it("draws the TeX view's math and chips with no element, handler or script URL from the draft", () => {
    const parent = document.body.appendChild(document.createElement("div"));
    const view = createTexView(parent, HOSTILE_TEX, CONTEXT, undefined);
    const drawn = [...parent.querySelectorAll(".draft-math, .draft-tex-inline, .draft-cite")];
    expect(drawn.length).toBeGreaterThanOrEqual(3);
    expect(drawn.flatMap((element) => unsafe(element))).toEqual([]);
    expect(parent.querySelectorAll("script, iframe, img:not(.cm-widgetBuffer), object, embed")).toHaveLength(0);
    view.destroy();
  });
});

describe("the lint rule that keeps them two", () => {
  const eslint = new ESLint({ cwd: process.cwd() });
  const WRITES = ["node.innerHTML = text;", "node.outerHTML = text;", 'node.insertAdjacentHTML("beforeend", text);', "document.write(text);"];

  it.each(WRITES)("refuses %s in any other file", async (write) => {
    const [result] = await eslint.lintText(`export function f(node: Element, text: string): void {\n  ${write}\n}\n`, { filePath: "src/document/other.ts" });
    expect(result!.messages.map((message) => message.ruleId)).toEqual(["no-restricted-syntax"]);
  });

  it.each(["src/document/patch.ts", "src/document/tex.ts"])("lets %s write markup, by name", async (filePath) => {
    const [result] = await eslint.lintText("export function f(node: Element, text: string): void {\n  node.innerHTML = text;\n}\n", { filePath });
    expect(result!.messages).toEqual([]);
  });
});
