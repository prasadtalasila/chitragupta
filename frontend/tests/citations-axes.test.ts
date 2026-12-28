import { describe, expect, it } from "vitest";

import { type Dated, layoutOf, type Shape } from "@/citations/axes";

const PANE = { width: 1200, height: 600 };
const SHAPE: Shape = { column: 72, fit: false, stretch: 1 };

function dated(count: number | null, year = 2020, id = `${year}-${count}`): Dated {
  return { id, year, count, estimated: false };
}

function many(counts: readonly number[], year = 2020): Dated[] {
  return counts.map((count, index) => dated(count, year, `p${index}`));
}

const CROWD = many(Array.from({ length: 30 }, (_, index) => 40 + index));

describe("where the papers stand", () => {
  it("one paper gets one year, two steps or more, and a place", () => {
    const found = layoutOf([dated(10)], PANE, SHAPE);
    expect(found.bands.map((band) => band.year)).toEqual([2020]);
    expect(found.steps.map((step) => step.count)).toEqual([10, 20]);
    expect(Object.values(found.at["2020-10"]!).every(Number.isFinite)).toBe(true);
    expect([found.width, found.height]).toEqual([1200, 600]);
  });

  it("counts from none to the most cited are inside the height, more citations higher", () => {
    const found = layoutOf([dated(0), dated(3), dated(161926)], PANE, SHAPE);
    const [none, few, most] = [0, 3, 161926].map((count) => found.at[`2020-${count}`]!.y);
    expect(none!).toBeGreaterThan(few!);
    expect(few!).toBeGreaterThan(most!);
    expect(none!).toBeLessThan(found.height);
    expect(most!).toBeGreaterThan(0);
    expect(found.steps[0]).toMatchObject({ count: 0, strong: true });
    expect(found.steps.at(-1)!.count).toBe(200000);
    expect(found.steps.filter((step) => step.strong).map((step) => step.count)).toEqual([0, 10, 100, 1000, 10000, 100000]);
  });

  it("the steps start at the smallest count and have no 0 unless a paper has it", () => {
    expect(layoutOf([dated(30), dated(90)], PANE, SHAPE).steps.map((step) => step.count)).toEqual([20, 50, 100]);
    expect(layoutOf([dated(0)], PANE, SHAPE).steps.map((step) => step.count)).toEqual([0, 1]);
  });

  it("an unknown count is on the 0 line", () => {
    const found = layoutOf([dated(null), dated(0, 2021), dated(5)], PANE, SHAPE);
    expect(found.at["2020-null"]!.y).toBe(found.at["2021-0"]!.y);
    expect(found.steps[0]!.count).toBe(0);
  });

  it("papers of one year and one count stand side by side, in the order of their IDs", () => {
    const found = layoutOf([dated(null, 2020, "b"), dated(null, 2020, "a")], PANE, SHAPE).at;
    expect(found.b!.y).toBe(found.a!.y);
    expect(found.b!.x - found.a!.x).toBeGreaterThanOrEqual(72);
  });

  it("a crowded step is taller than one with a single paper", () => {
    const { steps } = layoutOf([...CROWD, dated(3)], PANE, SHAPE);
    const at = (count: number) => steps.find((step) => step.count === count)!.y;
    expect(at(20) - at(100)).toBeGreaterThan(2 * (at(2) - at(10)));
  });

  it("thirty papers of one year never touch", () => {
    const found = Object.values(layoutOf(CROWD, PANE, SHAPE).at);
    for (const [index, one] of found.entries()) {
      for (const other of found.slice(index + 1)) expect(Math.hypot(one.x - other.x, one.y - other.y)).toBeGreaterThanOrEqual(12);
    }
  });

  it("the height is between one pane and three, and one is enough for a few papers", () => {
    const crowds = [2018, 2019, 2020, 2021].flatMap((year) => CROWD.map((each) => ({ ...each, year, id: `${year}${each.id}` })));
    const tall = layoutOf(crowds, PANE, SHAPE).height;
    expect(tall).toBeGreaterThan(600);
    expect(tall).toBeLessThanOrEqual(1800);
    expect(layoutOf([dated(5), dated(8, 2021)], PANE, SHAPE).height).toBe(600);
  });

  it("the axis is drawn out by the stretch, between one pane and six", () => {
    const height = (stretch: number) => layoutOf([dated(5)], PANE, { ...SHAPE, stretch }).height;
    expect([height(1.5), height(0.1), height(100)]).toEqual([900, 600, 3600]);
  });

  it("fitting takes the pane as it is, whatever the crowd and the stretch", () => {
    const found = layoutOf(CROWD, PANE, { ...SHAPE, fit: true, stretch: 3 });
    expect([found.width, found.height]).toEqual([1200, 600]);
    for (const { x, y } of Object.values(found.at)) {
      expect(x).toBeGreaterThan(0);
      expect(x).toBeLessThan(1200);
      expect(y).toBeGreaterThan(0);
      expect(y).toBeLessThan(600);
    }
  });

  it("a column is at least as wide as asked, and the graph then wider than the pane", () => {
    const years = Array.from({ length: 20 }, (_, index) => dated(5, 2000 + index));
    const found = layoutOf(years, PANE, { ...SHAPE, column: 100 });
    expect(found.column).toBe(100);
    expect(found.width).toBeGreaterThan(2000);
    expect(found.bands.every((band) => band.width >= 100)).toBe(true);
  });

  it("years without a paper are left out, and the bands follow each other", () => {
    const { bands } = layoutOf([dated(5, 2020), dated(5, 1961), dated(5, 1999)], PANE, SHAPE);
    expect(bands.map((band) => band.year)).toEqual([1961, 1999, 2020]);
    expect(bands[1]!.x).toBeCloseTo(bands[0]!.x + bands[0]!.width);
  });

  it("an estimated year has a band like any other", () => {
    const { bands, at } = layoutOf([dated(5), { ...dated(5, 2017, "guess"), estimated: true }], PANE, SHAPE);
    expect(bands.map((band) => band.year)).toEqual([2017, 2020]);
    expect(at.guess!.x).toBeLessThan(bands[1]!.x);
  });

  it("the order the papers come in changes nothing", () => {
    expect(layoutOf([...CROWD].reverse(), PANE, SHAPE)).toEqual(layoutOf(CROWD, PANE, SHAPE));
  });

  it("no papers are an empty graph", () => {
    expect(layoutOf([], PANE, SHAPE)).toEqual({ width: 1200, height: 600, bands: [], steps: [], at: {}, column: 72 });
  });
});
