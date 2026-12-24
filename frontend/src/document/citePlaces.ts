import type { StateCore, Token } from "markdown-it";

// `from` is where the token's text starts in its block's inline text; `locate` gives an offset from there its place.
export interface CiteMeta {
  from: number;
  locate(offset: number): string;
}

export function metaOf(token: Token): CiteMeta {
  return token.meta as unknown as CiteMeta;
}

type Locate = (offset: number) => string;

// `line:column`, the column in characters.
export function placed(line: number, before: string): string {
  return `${line}:${[...before].length}`;
}

function inBlock(source: readonly string[], token: Token): Locate {
  const [from, to] = token.map!;
  const lines = token.content.split("\n");
  return (offset) => {
    // A heading's attribute was a line of its own, so the lines no longer pair up.
    if (lines.length !== to - from) return `${from + 1}-${to}`;
    const before = token.content.slice(0, offset).split("\n");
    const index = before.length - 1;
    const text = lines[index]!.trimStart();
    const written = source[from + index]!;
    const start = written.indexOf(text);
    if (start === -1) return String(from + index + 1);
    return placed(from + index + 1, written.slice(0, start + before[index]!.length - (lines[index]!.length - text.length)));
  };
}

// The cells of one row, left to right: each starts where only bars and spaces stand between it and the one before.
// After a cell not found as written (an escaped bar), no later one is placed: its text could be found in that cell.
function inRow(source: readonly string[], row: number): (cell: Token) => Locate {
  const written = source[row]!;
  let past: number | null = null;
  let lost = false;
  return ({ content }) => {
    const start = written.indexOf(content, past ?? 0);
    lost ||= start === -1 || content.includes("|") || (past !== null && /[^\s|]/.test(written.slice(past, start)));
    if (lost) return () => String(row + 1);
    if (content) past = start + content.length;
    return (offset) => placed(row + 1, written.slice(0, start + offset));
  };
}

// Gives every citation token its `locate`, from the block the parser took its text from. A caption is parsed apart
// from the draft, so its citations have `caption`, the lines it is written on.
export function locateCites(state: StateCore): void {
  const source = state.src.split("\n");
  let cells: ((cell: Token) => Locate) | null = null;
  for (const token of state.tokens) {
    if (token.type === "tr_open") cells = inRow(source, token.map![0]);
    if (token.type !== "inline") continue;
    const locate = state.inlineMode ? () => (state.env as { caption: string }).caption : token.map ? inBlock(source, token) : cells!(token);
    for (const child of token.children!) {
      if (child.type !== "draft_cites" && child.type !== "draft_cite") continue;
      const { from } = metaOf(child);
      child.meta = { from, locate: (offset) => locate(from + offset) } satisfies CiteMeta;
    }
  }
}
