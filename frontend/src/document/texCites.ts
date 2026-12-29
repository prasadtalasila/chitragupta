import type { Text } from "@codemirror/state";

import { placed } from "./citePlaces";

export interface TexCite {
  citekey: string;
  from: number;
  to: number;
  at: string;
}

// The core's rules, in `core/markup/citekeys.py` and `core/markup/code_regions.py`: what LaTeX does not read as text,
// and every command whose name holds "cite".
const VERBATIM = /\\begin\{(verbatim|lstlisting|minted)\*?\}[\s\S]*?\\end\{\1\*?\}/g;
const INERT = /\\verb\*?([^A-Za-z\s])[^\n]*?\1|(\\(?:url|href)\{[^}\n]*\}|\\[\s\S])|%[^\n]*/g;
const WS = String.raw`[ \t]*(?:\n[ \t]*)?`;
const COMMAND = new RegExp(String.raw`\\[A-Za-z]*[Cc]ite[A-Za-z]*(?:${WS}\*)?(?:${WS}\[[^\]]*\])*${WS}(\{[^}]+\}(?:(?:\[[^\]]*\]){0,2}\{[^}]+\})*)`, "g");
const GROUP = /\[[^\]]*\]|\{([^}]+)\}/g;

function blank(text: string): string {
  return text.replace(/[^\n]/g, " ");
}

// Each key in the braces of a cite command, with its offset from the first of them.
export function keysIn(braced: string): { key: string; from: number }[] {
  let cursor = 0;
  return braced.split(",").flatMap((part) => {
    const from = cursor + part.length - part.trimStart().length;
    cursor += part.length + 1;
    const key = part.trim();
    return key ? [{ key, from }] : [];
  });
}

// What is read as text, the rest blanked in place. Markdown has only the verbatim environments of LaTeX's inert parts.
export function liveText(text: string, latex: boolean): string {
  const live = text.replace(VERBATIM, blank);
  return latex ? live.replace(INERT, (found, _delimiter, kept) => (kept ? found : blank(found))) : live;
}

export function texCites(doc: Text, live = liveText(doc.toString(), true)): TexCite[] {
  const cites: TexCite[] = [];
  for (const command of live.matchAll(COMMAND)) {
    const groups = command.index + command[0].length - command[1]!.length;
    for (const group of command[1]!.matchAll(GROUP)) {
      for (const { key, from: within } of keysIn(group[1] ?? "")) {
        const from = groups + group.index + 1 + within;
        const line = doc.lineAt(from);
        cites.push({ citekey: key, from, to: from + key.length, at: placed(line.number, line.text.slice(0, from - line.from)) });
      }
    }
  }
  return cites;
}
