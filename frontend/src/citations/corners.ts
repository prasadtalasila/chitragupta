export interface Point {
  x: number;
  y: number;
}

// `half`: how far its mark reaches from its middle.
export interface Mark extends Point {
  half: number;
}

export interface Corners {
  weights: number[];
  distances: number[];
}

// `end`: where the link leaves the chosen paper, from its middle; null is wherever its first stretch meets the mark.
export interface Route {
  points: Point[];
  end: Point | null;
}

const GAP = 2;
// How far from the chosen paper's own height a link may run to pass another paper by.
const LANES = [0, 9, 14, 19, 24, 29, 34, 39, 44];

// The points a link bends at, in cytoscape's terms: how far along the straight line between its ends, and how far to its side.
export function cornersOf(from: Point, to: Point, points: readonly Point[]): Corners {
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  const length = Math.hypot(dx, dy) || 1;
  return {
    weights: points.map(({ x, y }) => ((x - from.x) * dx + (y - from.y) * dy) / length ** 2),
    distances: points.map(({ x, y }) => ((y - from.y) * dx - (x - from.x) * dy) / length),
  };
}

function met(way: readonly Point[], marks: readonly Mark[]): number {
  let found = 0;
  for (const { x, y, half } of marks) {
    const reach = half + GAP;
    for (const [index, a] of way.slice(0, -1).entries()) {
      const b = way[index + 1]!;
      if (x > Math.min(a.x, b.x) - reach && x < Math.max(a.x, b.x) + reach && y > Math.min(a.y, b.y) - reach && y < Math.max(a.y, b.y) + reach) found += 1;
    }
  }
  return found;
}

// Level, `aside` from the chosen paper's height, then up or down at `turn`, then level to the other.
function routeAt(chosen: Mark, other: Point, turn: number, aside: number): Route {
  const y = chosen.y + aside;
  const bends = [{ x: turn, y }, { x: turn, y: other.y }];
  if (aside === 0) return { points: bends, end: null };
  if (Math.abs(aside) >= chosen.half) return { points: [{ x: chosen.x, y }, ...bends], end: { x: 0, y: Math.sign(aside) * chosen.half } };
  return { points: bends, end: { x: Math.sign(turn - chosen.x) * Math.sqrt(chosen.half ** 2 - aside ** 2), y: aside } };
}

// Along the chosen paper's height, or beside it where another paper is in the way: the nearest way through no other paper,
// or through the fewest.
export function routeOf(chosen: Mark, other: Point, turn: number, marks: readonly Mark[], height: number): Route {
  let best = routeAt(chosen, other, turn, 0);
  let fewest = Infinity;
  const towards = other.y < chosen.y ? -1 : 1;
  for (const aside of LANES.flatMap((lane) => (lane ? [lane * towards, -lane * towards] : [0]))) {
    if (chosen.y + aside < GAP || chosen.y + aside > height - GAP) continue;
    const route = routeAt(chosen, other, turn, aside);
    const start = route.end ? { x: chosen.x + route.end.x, y: chosen.y + route.end.y } : chosen;
    const over = met([start, ...route.points, other], marks);
    if (over < fewest) [best, fewest] = [route, over];
    if (!over) break;
  }
  return best;
}
