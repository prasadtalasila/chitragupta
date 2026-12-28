import { describe, expect, it } from "vitest";

import type { TopicGraph } from "@/api/generated/api/topic-graph";
import { centreOf, circlesOf, labelSide, linksDrawn } from "@/topics/circles";

type Topics = Parameters<typeof circlesOf>[0];
type Links = Parameters<typeof circlesOf>[1];

const RADIUS = 9;
const names = (prefix: string, count: number) => Array.from({ length: count }, (_, index) => `${prefix}${index}`);
const topics = (chosen: readonly string[], near: readonly string[]): Topics => [...chosen.map((label) => ({ label, step: 0, radius: 15 })), ...near.map((label) => ({ label, step: 1, radius: RADIUS }))];
const joined = (from: string, to: readonly string[]): Links => to.map((b) => ({ a: from, b }));
const apart = (a: { x: number; y: number }, b: { x: number; y: number }) => Math.hypot(a.x - b.x, a.y - b.y);

function box(found: ReturnType<typeof circlesOf>, labels: readonly string[]) {
  const [xs, ys] = [labels.map((label) => found[label]!.x), labels.map((label) => found[label]!.y)];
  return { x1: Math.min(...xs), x2: Math.max(...xs), y1: Math.min(...ys), y2: Math.max(...ys) };
}

describe("the circles of the topic graph", () => {
  it("put a chosen topic in the middle of the ones linked to it", () => {
    const near = names("n", 22);
    const found = circlesOf(topics(["one"], near), joined("one", near), ["one"]);
    const distances = near.map((label) => apart(found.one!, found[label]!));
    expect(Math.max(...distances) / Math.min(...distances)).toBeLessThan(1.05);
    expect(Math.min(...distances)).toBeGreaterThan(40);
  });

  it("stand the topics two choices share between their circles", () => {
    const [left, right, both] = [names("l", 9), names("r", 9), names("s", 3)];
    const found = circlesOf(topics(["one", "two"], [...left, ...right, ...both]), [...joined("one", [...left, ...both]), ...joined("two", [...right, ...both])], ["one", "two"]);
    const middle = { x: (found.one!.x + found.two!.x) / 2, y: (found.one!.y + found.two!.y) / 2 };
    const far = Math.max(...[...left, ...right].map((label) => apart(found[label]!, middle)));
    for (const label of both) expect(apart(found[label]!, middle)).toBeLessThan(far * 0.7);
  });

  it("stand two circles without a link between them side by side", () => {
    const [left, right] = [names("l", 7), names("r", 12)];
    const found = circlesOf(topics(["one", "two"], [...left, ...right]), [...joined("one", left), ...joined("two", right)], ["one", "two"]);
    const boxes = [box(found, ["one", ...left]), box(found, ["two", ...right])].sort((a, b) => a.x1 - b.x1);
    const gap = boxes[1]!.x1 - boxes[0]!.x2;
    expect(gap).toBeGreaterThan(2 * RADIUS);
    expect(gap).toBeLessThanOrEqual(30 + 2 * 15 + 4);
    expect((boxes[0]!.y1 + boxes[0]!.y2) / 2).toBeCloseTo((boxes[1]!.y1 + boxes[1]!.y2) / 2, -1);
  });

  it("let no two of thirty topics touch, the ones two steps away among them", () => {
    const near = names("n", 14);
    const far = names("f", 15).map((label) => ({ label, step: 2, radius: RADIUS }));
    const links = [...joined("one", near), ...far.map(({ label }, index) => ({ a: near[index % near.length]!, b: label }))];
    const found = Object.values(circlesOf([...topics(["one"], near), ...far], links, ["one"]));
    expect(found).toHaveLength(30);
    for (const [index, one] of found.entries()) for (const other of found.slice(index + 1)) expect(apart(one, other)).toBeGreaterThanOrEqual(2 * RADIUS);
  });

  it.each([[2, 1], [2, 3], [2, 8], [3, 3], [3, 7]])("draw no link through another topic where %i choices share all their %i others", (many, count) => {
    const [chosen, both] = [names("c", many), names("s", count)];
    const links = [...chosen.flatMap((label) => joined(label, both)), ...chosen.flatMap((a, index) => joined(a, chosen.slice(index + 1)))];
    const found = circlesOf(topics(chosen, both), links, chosen);
    for (const { a, b } of links) {
      for (const label of [...chosen, ...both].filter((one) => one !== a && one !== b)) {
        const [from, to, at] = [found[a]!, found[b]!, found[label]!];
        const along = Math.max(0, Math.min(1, ((at.x - from.x) * (to.x - from.x) + (at.y - from.y) * (to.y - from.y)) / apart(from, to) ** 2));
        expect(apart(at, { x: from.x + along * (to.x - from.x), y: from.y + along * (to.y - from.y) }), `${label} on ${a} to ${b}`).toBeGreaterThan(RADIUS);
      }
    }
  });

  it.each([1, 2, 4])("leave a link of %i others long enough to press", (count) => {
    const near = names("n", count);
    const found = circlesOf(topics(["one"], near), joined("one", near), ["one"]);
    for (const label of near) expect(apart(found.one!, found[label]!)).toBeGreaterThanOrEqual(89);
  });

  it.each([1, 2, 5])("are plain and quick for hundreds of topics around %i, none touching another", (many) => {
    const chosen = names("c", many);
    const own = chosen.map((label) => names(`${label}-`, 40));
    const both = names("s", many > 1 ? 20 : 0);
    const far = names("f", 300).map((label) => ({ label, step: 2, radius: RADIUS }));
    const links = [...chosen.flatMap((label, index) => joined(label, [...own[index]!, ...both])), ...far.map(({ label }, index) => ({ a: own[0]![index % 40]!, b: label }))];
    const found = circlesOf([...topics(chosen, [...own.flat(), ...both]), ...far], links, chosen);
    for (const [index, label] of chosen.entries()) for (const other of own[index]!) expect(apart(found[label]!, found[other]!)).toBeCloseTo((40 * 50) / (2 * Math.PI));
    const all = Object.values(found);
    expect(all).toHaveLength(many * 41 + both.length + 300);
    for (const [index, one] of all.entries()) for (const other of all.slice(index + 1)) if (apart(one, other) < 2 * RADIUS) expect([one, other]).toBeNull();
  });

  it("are the same each time", () => {
    const near = names("n", 12);
    const ask = () => circlesOf(topics(["one"], near), joined("one", near), ["one"]);
    expect(ask()).toEqual(ask());
  });

  it.each([0, 1, 2, 3])("have a place for a topic with %i others", (count) => {
    const near = names("n", count);
    const found = circlesOf(topics(["one"], near), joined("one", near), ["one"]);
    expect(Object.keys(found)).toHaveLength(count + 1);
    for (const { x, y } of Object.values(found)) expect([Number.isFinite(x), Number.isFinite(y)]).toEqual([true, true]);
  });

  it("are none for no topics", () => {
    expect(circlesOf([], [], [])).toEqual({});
  });
});

describe("the middle of a circle", () => {
  it("is found from some of its points, and is the mean of points on one line", () => {
    const at = (angle: number) => ({ x: 10 + 50 * Math.cos(angle), y: -4 + 50 * Math.sin(angle) });
    const found = centreOf([0, 0.5, 1.1, 2].map(at));
    expect(found.x).toBeCloseTo(10);
    expect(found.y).toBeCloseTo(-4);
    expect(centreOf([{ x: 0, y: 0 }, { x: 10, y: 0 }, { x: 20, y: 0 }])).toEqual({ x: 10, y: 0 });
  });
});

describe("the links that are drawn", () => {
  const edge = { jaccard: 0, overlap_coeff: 0, p_value: 0, shared: ["p", "q"] };
  const graph = {
    edges_overlap: [
      { a: "one", b: "two", ...edge },
      { a: "one", b: "near", ...edge },
      { a: "near", b: "beside", ...edge },
      { a: "near", b: "far", ...edge },
      { a: "one", b: "gone", ...edge },
    ],
    edges_semantic: [{ a: "near", b: "one", similarity: 0.5, bridge: ["p", "q"] }],
  } as unknown as TopicGraph;
  const around = [{ label: "one", step: 0 }, { label: "two", step: 0 }, { label: "near", step: 1 }, { label: "beside", step: 1 }, { label: "far", step: 2 }];
  const drawn = (families: ("overlap" | "semantic")[]) => linksDrawn(graph, around, families).map(({ family, a, b }) => `${family}:${a}-${b}`);

  it("join one step to the next, or two chosen topics, in the kinds asked for", () => {
    expect(drawn(["overlap", "semantic"])).toEqual(["overlap:one-two", "overlap:one-near", "overlap:near-far", "semantic:near-one"]);
    expect(drawn(["semantic"])).toEqual(["semantic:near-one"]);
  });
});

describe("the side a name stands on", () => {
  it.each([
    [{ x: 50, y: 0 }, "right"],
    [{ x: -50, y: 10 }, "left"],
    [{ x: 5, y: -50 }, "top"],
    [{ x: 5, y: 50 }, "bottom"],
    [{ x: 0, y: 0 }, "bottom"],
  ])("is away from the middle: %o", (at, side) => {
    expect(labelSide(at, { x: 0, y: 0 })).toBe(side);
  });
});
