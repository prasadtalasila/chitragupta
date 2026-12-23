export interface Range {
  from: number;
  to: number;
}

// `structure`: equations, code, tables and figure markers. `read`: the text with everything pandoc or TeX does not
// print blanked, each offset kept. A cheap reading of the core's `Place`: where the two differ, this one must accept,
// since the server still answers.
export interface Prose {
  structure: Range[];
  read: string;
}

const OPENER = /^((?:[ \t>]|[-*+][ \t]|\d+[.)][ \t])*)(`{3,}|~{3,})[ \t]*(\{[^}\n]*\}|\S+)?[ \t]*$/;
const RAW_TEX = /^`*[ \t]*\{=(?:latex|tex)\}/;
const INLINE_CODE = /(?<!`)(`+)(?!`)(?:(?!\n[ \t]*\n)[\s\S])*?(?<!`)\1(?!`)/g;
const COMMENT = /<!--[\s\S]*?-->/g;
const FIGURE = /^[ \t]*<!--[ \t]*figure:[ \t]*\S+[ \t]*-->[ \t]*$/gm;
const MATH = /https?:\/\/\S+|\$\$[\s\S]*?\$\$|\$[^$\n]+\$/g;

const TEX_VERBATIM = /\\begin\{(verbatim|lstlisting|minted)\*?\}[\s\S]*?\\end\{\1\*?\}/g;
const TEX_TABLE = /\\begin\{(tabular|tabularx|longtable)(\*?)\}[\s\S]*?\\end\{\1\2\}/g;
const TEX_FIGURE = /^[ \t]*(?:\\(?:input|include)\{[^}]+\}[ \t]*\n(?:[ \t]*\n)*[ \t]*)?%[ \t]*figure:[ \t]*\S+[ \t]*$/gm;
const TEX_MATH =
  /\\begin\{(equation|align|gather|multline|eqnarray|displaymath)(\*?)\}[\s\S]*?\\end\{\1\2\}|(?<!\\)%[^\n]*|\$\$[\s\S]*?\$\$|\$[^$\n]+\$|\\\[[\s\S]*?\\\]|\\\([\s\S]*?\\\)/g;
const DISPLAYED = /^(?:\$\$|\\\[|\\begin)/;
// An escape is taken whole and kept, so `\%` opens no comment.
const TEX_INERT = /\\verb\*?([^A-Za-z\s])[^\n]*?\1|(\\(?:url|href)\{[^}\n]*\}|\\[\s\S])|%[^\n]*/g;

const blank = (text: string) => text.replace(/[^\n]/g, " ");

function rangesOf(text: string, pattern: RegExp): Range[] {
  return [...text.matchAll(pattern)].map((found) => ({ from: found.index, to: found.index + found[0].length }));
}

function displayed(text: string, pattern: RegExp): Range[] {
  return rangesOf(text, pattern).filter(({ from }) => DISPLAYED.test(text.slice(from, from + 6)));
}

function blanked(text: string, ranges: readonly Range[]): string {
  return ranges.reduce((held, { from, to }) => held.slice(0, from) + blank(held.slice(from, to)) + held.slice(to), text);
}

// The row that closes the fence opened at `row`, negative for a raw LaTeX one, whose text is prose; else `row` itself.
function closing(rows: readonly string[], row: number): number {
  const opened = OPENER.exec(rows[row]!);
  if (!opened) return row;
  const [, , mark, info = ""] = opened;
  const closer = new RegExp(`^[ \\t>]*${mark![0]}{${mark!.length},}[ \\t]*$`);
  const last = rows.findIndex((line, index) => index > row && closer.test(line));
  if (last < 0) return row;
  return RAW_TEX.test(info) ? -last : last;
}

function fences(text: string): Range[] {
  const rows = text.split("\n");
  const found: Range[] = [];
  let at = 0;
  for (let row = 0; row < rows.length; row += 1) {
    const last = closing(rows, row);
    const held = rows.slice(row, Math.abs(last) + 1).join("\n");
    if (last > row) found.push({ from: at, to: at + held.length });
    at += held.length + 1;
    row = Math.abs(last);
  }
  return found;
}

function markdown(text: string): Prose {
  const code = fences(text);
  const unfenced = blanked(text, code);
  const read = unfenced.replace(INLINE_CODE, (all: string) => (RAW_TEX.test(all) ? all : blank(all))).replace(COMMENT, blank);
  return { structure: [...code, ...rangesOf(unfenced, FIGURE), ...displayed(read, MATH)], read };
}

function latex(text: string): Prose {
  const code = rangesOf(text, TEX_VERBATIM);
  const shown = blanked(text, code);
  const read = shown.replace(TEX_INERT, (all: string, _: string, escaped?: string) => escaped ?? blank(all));
  return { structure: [...code, ...rangesOf(text, TEX_TABLE), ...rangesOf(shown, TEX_FIGURE), ...displayed(shown, TEX_MATH)], read };
}

export function proseOf(text: string, tex: boolean): Prose {
  return tex ? latex(text) : markdown(text);
}
