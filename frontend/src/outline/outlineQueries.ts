// The syntax of chitragupta/core/draft/dossier/_outline.py's parser: a `##`-or-deeper heading, a `queries:` label
// alone on its line, then one `- ` bullet per query; lines inside an HTML comment are not structure.
const HEADING = /^(#{2,6})\s+(.*)$/;
const QUERIES = /^queries:\s*$/i;
const ITEM = /^-\s+(.*)$/;

export function queryOf(typed: string): string {
  return typed.split(/\s+/).filter(Boolean).join(" ");
}

function live(lines: readonly string[]): boolean[] {
  let commented = false;
  return lines.map((raw) => {
    const line = raw.trimEnd();
    if (commented) {
      commented = !line.includes("-->");
      return false;
    }
    const stripped = line.trimStart();
    if (!stripped.startsWith("<!--")) return true;
    commented = !stripped.slice(4).includes("-->");
    return false;
  });
}

// `text` with `query` added to the last section headed `heading`, the one the parser keeps, after its queries or in
// a new `queries:` block below the section's last line; null when no section has that heading.
export function withQuery(text: string, heading: string, query: string): string | null {
  const eol = text.includes("\r\n") ? "\r\n" : "\n";
  const lines = text.split(/\r?\n/);
  const shown = live(lines);
  const headings = lines.flatMap((line, at) => {
    const found = shown[at] ? HEADING.exec(line.trimEnd()) : null;
    return found ? [{ at, heading: found[2]!.trim() }] : [];
  });
  const index = headings.findLastIndex((found) => found.heading === heading);
  if (index < 0) return null;
  const start = headings[index]!.at;
  const end = headings[index + 1]?.at ?? lines.length;
  const entry = `- ${query}`;
  let label = -1;
  for (let at = start + 1; at < end; at += 1) if (shown[at] && QUERIES.test(lines[at]!.trimEnd())) label = at;
  if (label >= 0) {
    let last = label;
    while (last + 1 < end && ITEM.test(lines[last + 1]!.trimEnd())) last += 1;
    lines.splice(last + 1, 0, entry);
  } else {
    let last = end - 1;
    while (last > start && !lines[last]!.trim()) last -= 1;
    lines.splice(last + 1, 0, "", "queries:", entry);
  }
  return lines.join(eol);
}
