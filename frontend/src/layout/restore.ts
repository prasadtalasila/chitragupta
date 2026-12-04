// One panel resized to `px`, which moves only the edge on its right.
export interface Move {
  panel: number;
  px: number;
}

const MOVED = 0.5;

function edges(sizes: readonly number[]): number[] {
  let at = 0;
  return sizes.slice(0, -1).map((px) => (at += px));
}

// After a drag on the handle between panels `handle` and `handle + 1`, puts every other panel back at its `start`
// width and takes what they lost from the neighbour that grew, which is where Reka put it. Edges moving left go
// first, left to right, then edges moving right, right to left, so no move squeezes a panel below its end width and
// Reka never takes from a third.
export function restoreMoves(start: readonly number[], end: readonly number[], handle: number): Move[] {
  const near = (panel: number) => panel === handle || panel === handle + 1;
  const far = end.map((_, panel) => panel).filter((panel) => !near(panel));
  if (far.every((panel) => Math.abs(end[panel]! - start[panel]!) < MOVED)) return [];
  const target = end.map((px, panel) => (near(panel) ? px : start[panel]!));
  const grew = end[handle]! - start[handle]! >= end[handle + 1]! - start[handle + 1]! ? handle : handle + 1;
  target[grew]! += far.reduce((sum, panel) => sum + end[panel]! - start[panel]!, 0);
  const now = edges(end);
  const goal = edges(target);
  const left = goal.flatMap((px, edge) => (px < now[edge]! - MOVED ? [edge] : []));
  const right = goal.flatMap((px, edge) => (px > now[edge]! + MOVED ? [edge] : [])).reverse();
  return [...left, ...right].map((edge) => {
    const px = goal[edge]! - (edge > 0 ? now[edge - 1]! : 0);
    now[edge] = goal[edge]!;
    return { panel: edge, px };
  });
}
