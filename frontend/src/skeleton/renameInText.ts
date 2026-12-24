import type { HeadingMismatch } from "@/api/skeleton";

const HEADING = /^\s*(#{1,6}\s|\\(chapter|(sub){0,2}section|paragraph)\b)/;

// The draft's text with that one heading as the outline has it, or null when no heading line holds the draft's words.
// The line the core read comes first: the text may have moved since.
export function renameInText(text: string, { draft, outline, line }: HeadingMismatch): string | null {
  const lines = text.split("\n");
  const holds = (at: number) => HEADING.test(lines[at] ?? "") && lines[at]!.includes(draft!);
  const at = holds(line! - 1) ? line! - 1 : lines.findIndex((_, index) => holds(index));
  if (at < 0) return null;
  lines[at] = lines[at]!.replace(draft!, () => outline);
  return lines.join("\n");
}
