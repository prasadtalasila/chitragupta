export interface Point {
  x: number;
  y: number;
}

export interface Corners {
  weights: [number, number];
  distances: [number, number];
}

// The two corners of a link that runs level from one end, turns up or down beside `near`, and runs level to the
// other, in cytoscape's terms: how far along the straight line between the ends, and how far to its side.
export function cornersOf(from: Point, to: Point, near: Point, side: -1 | 1, offset: number): Corners {
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  const length = Math.hypot(dx, dy) || 1;
  const across = near.x + side * offset - from.x;
  const along = (down: number) => (across * dx + down * dy) / length ** 2;
  const aside = (down: number) => (down * dx - across * dy) / length;
  return { weights: [along(0), along(dy)], distances: [aside(0), aside(dy)] };
}
