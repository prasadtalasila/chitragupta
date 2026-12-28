import { describe, expect, it } from "vitest";

import { cornersOf, type Point } from "@/citations/corners";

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
  const chosen = { x: 100, y: 400 };
  const other = { x: 500, y: 50 };

  it("run along the chosen paper's height and turn beside the other", () => {
    near(drawn(chosen, other, cornersOf(chosen, other, other, -1, 20)), [{ x: 480, y: 400 }, { x: 480, y: 50 }]);
    near(drawn(other, chosen, cornersOf(other, chosen, other, 1, 20)), [{ x: 520, y: 50 }, { x: 520, y: 400 }]);
  });

  it.each([
    ["the same year", { x: 100, y: 90 }],
    ["the same height", { x: 300, y: 400 }],
    ["a newer cited paper", { x: 40, y: 90 }],
    ["the same place", { x: 100, y: 400 }],
  ])("are numbers for %s", (_, to) => {
    const { weights, distances } = cornersOf(chosen, to, to, -1, 12);
    expect([...weights, ...distances].every(Number.isFinite)).toBe(true);
  });

  it("keep apart the two links of papers that cite each other", () => {
    const there = drawn(chosen, other, cornersOf(chosen, other, other, -1, 12));
    const back = drawn(other, chosen, cornersOf(other, chosen, other, 1, 12));
    expect(Math.abs(there[0]!.x - back[0]!.x)).toBeCloseTo(24);
  });
});
