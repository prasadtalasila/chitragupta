import katex from "katex";

// MathML only, with every style attribute dropped, as `@/document/math` does: the page's CSP refuses them. `trust`
// stays off, so an untrusted paper's \href and \htmlData write nothing.
function attempt(tex: string): string | null {
  try {
    return katex.renderToString(tex, { output: "mathml", displayMode: true, throwOnError: true, strict: "ignore" }).replace(/\sstyle="[^"]*"/g, "");
  } catch {
    return null;
  }
}

// The parser writes an aligned block's `&` and `\\` without the environment they belong to.
export function typeset(tex: string): string | null {
  return attempt(tex) ?? attempt(`\\begin{aligned}${tex}\\end{aligned}`);
}
