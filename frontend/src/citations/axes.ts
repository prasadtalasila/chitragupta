import type { Point } from "./corners";

export interface Dated {
  id: string;
  year: number;
  count: number | null;
  estimated: boolean;
}

export interface Pane {
  width: number;
  height: number;
}

// `column`: the least width of one, in pixels. `stretch`: how much taller than it needs to be.
export interface Shape {
  column: number;
  fit: boolean;
  stretch: number;
}

export interface Band {
  year: number;
  x: number;
  width: number;
}

// `strong`: 0 or a power of ten.
export interface Step {
  count: number;
  y: number;
  strong: boolean;
}

export interface Layout {
  width: number;
  height: number;
  bands: Band[];
  steps: Step[];
  at: Record<string, Point>;
  column: number;
}

// The room for the counts at the left, and around the papers.
export const COUNTS = 52;
const RIGHT = 12;
const TOP = 26;
const BOTTOM = 22;

const STEP = 30;
const APART = 26;
const COLUMN = 50;
const PANES = 3;
export const MOST_PANES = 6;
const GROWTH = 20;

const sum = (numbers: readonly number[]) => numbers.reduce((total, each) => total + each, 0);

// 1, 2, 5, 10, 20, 50 and so on: the last one at or below `least`, up to the first at or above `most`.
function ladder(least: number, most: number): number[] {
  const found: number[] = [];
  for (let power = 1; ; power *= 10) {
    for (const each of [1, 2, 5].map((digit) => digit * power)) {
      if (each <= least) found.length = 0;
      found.push(each);
      if (each >= most && found.length > 1) return found;
    }
  }
}

function countsShown(papers: readonly Dated[]): number[] {
  const known = papers.map((paper) => paper.count ?? 0).filter((count) => count > 0);
  const zero = known.length < papers.length ? [0] : [];
  if (!known.length) return [0, 1];
  const steps = ladder(Math.min(...known), Math.max(...known));
  return [...zero, ...steps];
}

// Which step a count is in, and how far up it by its logarithm.
function placeOf(count: number, counts: readonly number[]): { step: number; part: number } {
  const step = Math.min(counts.findLastIndex((each) => each <= count), counts.length - 2);
  const [low, high] = [counts[step]!, counts[step + 1]!];
  return { step, part: low === 0 ? 0 : Math.log(count / low) / Math.log(high / low) };
}

interface Placed {
  id: string;
  step: number;
  part: number;
}

interface Drawn {
  height: number;
  ys: number[];
  lanes: Map<string, number>;
  widths: number[];
  columns: number;
}

// Papers of one year too close in height go side by side, in the first column with room.
function drawnAt(height: number, years: readonly Placed[][], crowds: readonly number[]): Drawn {
  const room = height - BOTTOM - TOP;
  const base = Math.min(STEP, (room / crowds.length) * 0.6);
  const share = (room - base * crowds.length) / sum(crowds.map((crowd) => crowd ** 2));
  const heights = crowds.map((crowd) => base + share * crowd ** 2);
  const ys = [height - BOTTOM];
  for (const each of heights) ys.push(ys.at(-1)! - each);
  const lanes = new Map<string, number>();
  const widths = years.map((papers) => {
    const ends: number[] = [];
    for (const paper of papers) {
      const up = height - ys[paper.step]! + heights[paper.step]! * paper.part;
      const free = ends.findIndex((end) => up - end >= APART);
      const lane = free < 0 ? ends.length : free;
      ends[lane] = up;
      lanes.set(paper.id, lane);
    }
    return ends.length;
  });
  return { height, ys, lanes, widths, columns: sum(widths) };
}

function chosenHeight(pane: Pane, shape: Shape, years: readonly Placed[][], crowds: readonly number[]): Drawn {
  if (shape.fit) return drawnAt(pane.height, years, crowds);
  const tries: Drawn[] = [];
  for (let height = pane.height; height <= pane.height * PANES; height += GROWTH) tries.push(drawnAt(height, years, crowds));
  const holds = Math.floor((pane.width - COUNTS - RIGHT) / COLUMN);
  const enough = Math.max(holds, Math.min(...tries.map((each) => each.columns)) + 1);
  const found = tries.find((each) => each.columns <= enough)!;
  const wanted = Math.min(Math.max(found.height * shape.stretch, pane.height), pane.height * MOST_PANES);
  return wanted === found.height ? found : drawnAt(wanted, years, crowds);
}

export function layoutOf(papers: readonly Dated[], pane: Pane, shape: Shape): Layout {
  if (!papers.length) return { ...pane, bands: [], steps: [], at: {}, column: shape.column };
  const counts = countsShown(papers);
  const byYear = new Map<number, Placed[]>();
  const sorted = [...papers].sort((a, b) => a.year - b.year || (a.count ?? 0) - (b.count ?? 0) || (a.id < b.id ? -1 : 1));
  for (const { id, year, count } of sorted) byYear.set(year, [...(byYear.get(year) ?? []), { id, ...placeOf(count ?? 0, counts) }]);
  const years = [...byYear.values()];
  const crowds = counts.slice(1).map((_, step) => Math.max(1, ...years.map((each) => each.filter((paper) => paper.step === step).length)));

  const drawn = chosenHeight(pane, shape, years, crowds);
  const spread = (pane.width - COUNTS - RIGHT) / drawn.columns;
  const column = shape.fit ? spread : Math.max(spread, shape.column);
  const bands: Band[] = [];
  const at: Record<string, Point> = {};
  let x = COUNTS;
  for (const [index, year] of [...byYear.keys()].entries()) {
    const width = drawn.widths[index]! * column;
    bands.push({ year, x, width });
    for (const { id, step, part } of years[index]!) {
      const [low, high] = [drawn.ys[step]!, drawn.ys[step + 1]!];
      at[id] = { x: x + column * (drawn.lanes.get(id)! + 0.5), y: low + (high - low) * part };
    }
    x += width;
  }
  const steps = counts.map((count, index) => ({ count, y: drawn.ys[index]!, strong: count === 0 || Number.isInteger(Math.log10(count)) }));
  return { width: shape.fit ? pane.width : x + RIGHT, height: drawn.height, bands, steps, at, column };
}
