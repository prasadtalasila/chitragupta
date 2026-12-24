import type { UnusedPick } from "@/api/skeleton";

const MARKER = /(Not grounded|Point):/;

// The claim or point as a point that says it has no source: `(uncited)` ends its supporting sentence, or stands in
// its place. The marker keeps its markup, Markdown's or LaTeX's.
export function keepUncited(now: string): string {
  const text = now.trimEnd().replace(MARKER, "Point:");
  return `${text}${text.includes("\n") ? " " : "\n"}(uncited)`;
}

const TEX_WORDS: Record<string, string> = { "\\": "\\textbackslash{}", "~": "\\textasciitilde{}", "^": "\\textasciicircum{}" };

// An unescaped `%` would comment out the rest of the line, the citation with it.
function escapedTex(words: string): string {
  return words.replace(/[\\~^%&#_${}]/g, (one) => TEX_WORDS[one] ?? `\\${one}`);
}

// A point that cites the pick, its own words left to the author. `caret`: where they go. The pick's words are quoted,
// since they are the paper's.
export function addPoint({ citekey, page, words }: UnusedPick, tex: boolean): { text: string; caret: number } {
  const marker = tex ? "\\textbf{Point:} " : "**Point:** ";
  const at = page === null ? "" : tex ? `[p.~${page}]` : `, p. ${page}`;
  const cited = tex ? `\\citep${at}{${citekey}}` : `[@${citekey}${at}]`;
  const quoted = tex ? `\`\`${escapedTex(words)}''` : `“${words}”`;
  return { text: `${marker}\n${words ? `${quoted} ` : ""}${cited}.`, caret: marker.length };
}
