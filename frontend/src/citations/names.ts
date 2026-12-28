import type { Layout } from "./axes";

export const TEXT = 10.5;
export const CHOSEN = 22;
export const OTHER = 12;

const LINE = 14;
const MARGIN = 2;

export interface Name {
  text: string;
  above: boolean;
  // From the paper's middle to the name's, in pixels.
  shift: number;
}

interface Box {
  x1: number;
  x2: number;
  y1: number;
  y2: number;
}

const widthOf = (text: string, bold: boolean) => text.length * TEXT * (bold ? 0.62 : 0.54);

// Wide enough for the longest name.
export function columnFor(names: readonly string[]): number {
  return Math.max(0, ...names.map((name) => widthOf(name, false))) + 10;
}

const meet = (a: Box, b: Box) => a.x1 < b.x2 && a.x2 > b.x1 && a.y1 < b.y2 && a.y2 > b.y1;

// Above or below a paper, or moved to one side; a name that would cover another or a paper is left out.
export function namesFor(papers: readonly { id: string; name: string }[], chosen: readonly string[], layout: Layout): Map<string, Name> {
  const drawn = papers.filter(({ id }) => layout.at[id]);
  const taken = drawn.map(({ id }): Box => {
    const [{ x, y }, half] = [layout.at[id]!, (chosen.includes(id) ? CHOSEN : OTHER) / 2 + 1];
    return { x1: x - half, x2: x + half, y1: y - half, y2: y + half };
  });
  const found = new Map<string, Name>();
  for (const { id, name } of [...drawn].sort((a, b) => Number(chosen.includes(b.id)) - Number(chosen.includes(a.id)))) {
    const { x, y } = layout.at[id]!;
    const half = widthOf(name, chosen.includes(id)) / 2;
    const clear = (chosen.includes(id) ? CHOSEN : OTHER) / 2 + MARGIN;
    for (const [above, aside] of [[true, 0], [false, 0], [true, -0.7], [true, 0.7], [false, -0.7], [false, 0.7]] as const) {
      const middle = Math.max(half + MARGIN, Math.min(layout.width - half - MARGIN, x + aside * half));
      const top = above ? y - clear - LINE : y + clear;
      const box = { x1: middle - half, x2: middle + half, y1: top, y2: top + LINE };
      if (top < 0 || top + LINE > layout.height || taken.some((each) => meet(box, each))) continue;
      taken.push(box);
      found.set(id, { text: name, above, shift: middle - x });
      break;
    }
  }
  return found;
}
