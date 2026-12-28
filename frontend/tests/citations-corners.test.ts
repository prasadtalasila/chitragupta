import { describe, expect, it } from "vitest";

import { cornersOf, type Point, routeOf } from "@/citations/corners";

// The points cytoscape draws: a weight along the line between the ends, and a distance to its side.
function drawn(from: Point, to: Point, { weights, distances }: ReturnType<typeof cornersOf>): Point[] {
  const [dx, dy] = [to.x - from.x, to.y - from.y];
  const length = Math.hypot(dx, dy);
  return weights.map((weight, index) => ({
    x: from.x + dx * weight - (dy / length) * distances[index]!,
    y: from.y + dy * weight + (dx / length) * distances[index]!,
  }));
}

function near(found: Point[], wanted: Point[]): void {
  for (const [index, { x, y }] of wanted.entries()) {
    expect(found[index]!.x).toBeCloseTo(x);
    expect(found[index]!.y).toBeCloseTo(y);
  }
}

describe("a link's corners", () => {
  const chosen = { x: 100, y: 400, half: 16 };
  const other = { x: 500, y: 50 };
  const way = (turn: number, marks: Parameters<typeof routeOf>[3] = [], from = chosen, height = 600) => routeOf(from, other, turn, marks, height);
  const paper = (x: number, y: number) => ({ x, y, half: 6 });

  it("run along the chosen paper's height and turn beside the other", () => {
    const { points, end } = way(480);
    expect(end).toBeNull();
    near(drawn(chosen, other, cornersOf(chosen, other, points)), [{ x: 480, y: 400 }, { x: 480, y: 50 }]);
    near(drawn(other, chosen, cornersOf(other, chosen, points.toReversed())), [{ x: 480, y: 50 }, { x: 480, y: 400 }]);
  });

  it.each([
    ["the same year", { x: 100, y: 90 }],
    ["the same height", { x: 300, y: 400 }],
    ["a newer cited paper", { x: 40, y: 90 }],
    ["the same place", { x: 100, y: 400 }],
  ])("are numbers for %s", (_, to) => {
    const { weights, distances } = cornersOf(chosen, to, routeOf(chosen, to, to.x - 12, [paper(200, 400)], 600).points);
    expect([...weights, ...distances].every(Number.isFinite)).toBe(true);
  });

  it("leave the mark a little higher where a paper stands on its height", () => {
    const { points, end } = way(480, [paper(300, 401)]);
    expect(points).toEqual([{ x: 480, y: 391 }, { x: 480, y: 50 }]);
    expect(Math.hypot(end!.x, end!.y)).toBeCloseTo(16);
    expect([end!.x > 0, end!.y]).toEqual([true, -9]);
  });

  it("leave it by the top where papers stand all along its sides", () => {
    const { points, end } = way(480, [paper(200, 400), paper(260, 388), paper(320, 412)]);
    expect(end).toEqual({ x: 0, y: -16 });
    expect(points[0]).toEqual({ x: 100, y: points[1]!.y });
    expect(points[1]!.y).toBeLessThan(380);
  });

  it("stay in the graph, and take the way through the fewest papers when none is free", () => {
    const low = { ...chosen, y: 585 };
    const above = Array.from({ length: 8 }, (_, index) => paper(300, 590 - index * 6));
    expect(way(480, above, low).points.every((point) => point.y < 598)).toBe(true);
    const wall = Array.from({ length: 30 }, (_, index) => paper(300, 200 + index * 12));
    expect(way(480, wall).points).toHaveLength(2);
  });
});
