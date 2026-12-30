import { getSections } from "@/api/feedback";

// A Markdown `#` is the draft's title, and LaTeX cuts no deeper than \subsection, as `draft diff` reads them.
const FIRST_LEVEL = 2;
const DEEPEST_TEX = 3;

// `repeated`: another section of the draft has the same title, so its line tells it apart.
export interface Part {
  title: string;
  start: number;
  repeated: boolean;
}

export async function partsOf(draft: string): Promise<Part[]> {
  const { sections } = await getSections(draft);
  const starts = (level: number) => (draft.endsWith(".tex") ? level <= DEEPEST_TEX : level >= FIRST_LEVEL);
  return sections.filter((one) => starts(one.level)).map(({ title, start }) => ({ title, start, repeated: sections.filter((other) => other.title === title).length > 1 }));
}
