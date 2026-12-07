import katex from "katex";
import type { MarkdownIt, StateBlock, StateInline } from "markdown-it";

// MathML only: KaTeX's HTML output needs inline style attributes, which the page's CSP refuses. Its error span
// carries one even in MathML mode, so every style attribute is dropped.
export function mathml(tex: string, display: boolean): string {
  const html = katex.renderToString(tex, { output: "mathml", displayMode: display, throwOnError: false });
  return html.replace(/\sstyle="[^"]*"/g, "");
}

const DOLLAR = 0x24;

function closing(src: string, from: number): number {
  for (let at = src.indexOf("$", from); at !== -1; at = src.indexOf("$", at + 1)) {
    if (src.charCodeAt(at - 1) !== 0x5c) return at;
  }
  return -1;
}

// Pandoc's rule: `$` opens only before a non-space and closes only after one, and not before a digit.
function inline(state: StateInline, silent: boolean): boolean {
  const { src, pos } = state;
  if (src.charCodeAt(pos) !== DOLLAR || src.charCodeAt(pos + 1) === DOLLAR || /\s/.test(src[pos + 1] ?? " ")) return false;
  const end = closing(src, pos + 1);
  if (end === -1 || /\s/.test(src[end - 1]!) || /\d/.test(src[end + 1] ?? "")) return false;
  if (!silent) state.push("math_inline", "math", 0).content = src.slice(pos + 1, end);
  state.pos = end + 1;
  return true;
}

function block(state: StateBlock, start: number, last: number, silent: boolean): boolean {
  const from = state.bMarks[start]! + state.tShift[start]!;
  const first = state.src.slice(from, state.eMarks[start]);
  if (!first.startsWith("$$")) return false;
  if (silent) return true;
  const body: string[] = [];
  let line = start;
  let rest = first.slice(2);
  for (;;) {
    const end = rest.indexOf("$$");
    if (end !== -1) {
      body.push(rest.slice(0, end));
      break;
    }
    body.push(rest);
    if (line + 1 >= last) break;
    line += 1;
    rest = state.src.slice(state.bMarks[line]! + state.tShift[line]!, state.eMarks[line]);
  }
  const token = state.push("math_block", "math", 0);
  token.content = body.join("\n").trim();
  token.map = [start, line + 1];
  token.block = true;
  state.line = line + 1;
  return true;
}

export function mathPlugin(md: MarkdownIt): void {
  md.inline.ruler.before("escape", "math_inline", inline);
  md.block.ruler.before("fence", "math_block", block, { alt: ["paragraph", "blockquote", "list"] });
  md.renderer.rules.math_inline = (tokens, index) => mathml(tokens[index]!.content, false);
  md.renderer.rules.math_block = (tokens, index) => `<div class="draft-math"${lineAttr(tokens[index]!.map!)}>${mathml(tokens[index]!.content, true)}</div>\n`;
}

export function lineAttr(map: [number, number]): string {
  return ` data-line="${map[0] + 1}"`;
}
