import { columnSpan, lineStarts } from "@/editor/columns";
import type { StyleFinding } from "@/editor/findings";

export interface Excerpt {
  before: string;
  match: string;
  after: string;
}

const joined = (text: string) => text.replace(/\s+/g, " ");

// The finding's sentence as the draft has it, parted at the words it is about; null for one about the whole draft.
export function excerptOf({ sentence, from, to }: StyleFinding, text: string): Excerpt | null {
  if (!sentence) return null;
  const starts = lineStarts(text);
  // The core's columns count from 0 with an end past the last; `columnSpan` counts from 1, the end included.
  const start = columnSpan(text, starts, sentence.from_line, sentence.from_col + 1, sentence.from_col + 1)?.from;
  const end = columnSpan(text, starts, sentence.to_line, sentence.to_col, sentence.to_col)?.to;
  if (start === undefined || end === undefined) return null;
  if (from === undefined || to === undefined) return { before: joined(text.slice(start, end)), match: "", after: "" };
  return { before: joined(text.slice(start, from)), match: joined(text.slice(from, to)), after: joined(text.slice(to, end)) };
}
