import { describe, expect, it } from "vitest";

import type { DiscoverGroups, DiscoverPath } from "@/api/generated/corpus/discover";
import { type Link, type Near, type Places } from "@/topics/circles";
import { type Around, aroundElements, CHOSEN, edgeId, type Grouped, groupedElements, radiusOf, structureOf } from "@/topics/elements";
import { TEXT, textAt, topicNames } from "@/topics/names";

import { ANOMALY, DATA, FACTORY, GRAPH, STANDARDS, TWIN } from "./topics-fixture";

const TWO = (DATA.groups["2"] as DiscoverGroups).groups;
const SINGLES = GRAPH.topics.map((topic) => ({ label: topic.label, members: [topic.label] }));
const GROUPED: Grouped = { graph: GRAPH, families: ["overlap", "semantic"], groups: TWO, opened: [], named: true, selected: null, link: null };

const near: Near[] = [{ label: TWIN, step: 0 }, { label: ANOMALY, step: 1 }, { label: STANDARDS, step: 1 }];
const links: Link[] = [{ a: ANOMALY, b: TWIN, family: "semantic" }, { a: TWIN, b: STANDARDS, family: "semantic" }];
const places: Places = { [TWIN]: { x: 0, y: 0 }, [ANOMALY]: { x: 100, y: 0 }, [STANDARDS]: { x: -100, y: 0 } };
const AROUND: Around = { graph: GRAPH, near, links, places, names: new Map([[TWIN, { text: TWIN, side: "bottom" }], [ANOMALY, { text: ANOMALY, side: "right" }]]), text: 12, path: null, selected: null, link: null };

const around = (own: Partial<Around> = {}, id: string) => aroundElements({ ...AROUND, ...own }).find((each) => each.data.id === id)!;
const grouped = (own: Partial<Grouped> = {}) => groupedElements({ ...GROUPED, ...own });
const classes = (own: Partial<Grouped>, id: string) => String(grouped(own).find((each) => each.data.id === id)?.classes);

describe("the topics around a choice", () => {
  it("stand where they were placed, the chosen one larger and the rest by their papers", () => {
    expect(aroundElements(AROUND).filter((each) => each.group === "nodes")).toHaveLength(3);
    expect(around({}, `t:${TWIN}`)).toMatchObject({ position: { x: 0, y: 0 }, classes: "seed chosen side-bottom", data: { name: TWIN, label: TWIN, size: 2 * CHOSEN, papers: 5, text: 12 } });
    expect(around({}, `t:${ANOMALY}`)).toMatchObject({ position: { x: 100, y: 0 }, classes: "seed side-right", data: { size: 2 * radiusOf(2) } });
    expect(radiusOf(60)).toBeGreaterThan(radiusOf(2));
    expect(radiusOf(5000)).toBe(17);
  });

  it("keep the name of one that has no room for it, to show on pointing", () => {
    expect(around({}, `t:${STANDARDS}`)).toMatchObject({ classes: "seed unnamed", data: { name: STANDARDS, label: "" } });
  });

  it("are joined by the links given, the chosen one marked in both its kinds", () => {
    const both: Link[] = [...links, { a: TWIN, b: ANOMALY, family: "overlap" }];
    const chosen = { links: both, link: [ANOMALY, TWIN] };
    expect(around(chosen, edgeId("semantic", TWIN, ANOMALY)).classes).toBe("semantic selected");
    expect(around(chosen, edgeId("overlap", TWIN, ANOMALY))).toMatchObject({ classes: "overlap selected", data: { kind: "link", a: TWIN, b: ANOMALY } });
    expect(around(chosen, edgeId("semantic", TWIN, STANDARDS)).classes).toBe("semantic");
    expect(around({ selected: ANOMALY }, `t:${ANOMALY}`).classes).toBe("seed selected side-right");
  });

  it("are marked where the route's path walked", () => {
    const path = DATA.pathSemantic as DiscoverPath;
    expect(around({ path }, edgeId("semantic", TWIN, STANDARDS)).classes).toBe("semantic path");
    expect(around({ path }, `t:${STANDARDS}`).classes).toBe("seed path unnamed");
    expect(around({ path }, `t:${ANOMALY}`).classes).toBe("seed side-right");
  });
});

describe("the groups", () => {
  it("draw a closed group as one box and bundle its edges, one per group pair and family", () => {
    const drawn = grouped();
    expect(drawn.filter((each) => each.data.kind === "group").map((each) => each.data.label)).toEqual(["topic-0 +1 · 2", "digital twin +2 · 3"]);
    const bundles = drawn.filter((each) => each.group === "edges");
    expect(bundles).toHaveLength(1);
    expect(bundles[0]).toMatchObject({ data: { family: "semantic", count: 6 }, classes: "semantic bundle" });
  });

  it("open a group in place inside its box, and keep a bundle to a closed one", () => {
    const drawn = grouped({ opened: ["digital twin +2"] });
    expect(drawn.find((each) => each.data.id === "g:digital twin +2")?.classes).toBe("box");
    expect(drawn.find((each) => each.data.id === `t:${TWIN}`)?.data.parent).toBe("g:digital twin +2");
    expect(drawn.filter((each) => String(each.classes).includes("bundle")).map((each) => each.data.count)).toEqual([2, 2, 2]);
  });

  it("open all together", () => {
    const drawn = grouped({ opened: "all" });
    expect(drawn.filter((each) => each.data.kind === "box")).toHaveLength(2);
    expect(drawn.filter((each) => each.data.kind === "topic")).toHaveLength(5);
  });

  it("draw a lone topic without a box, and edges between open topics one by one", () => {
    const drawn = grouped({ groups: SINGLES });
    expect(drawn.some((each) => each.data.kind === "box" || each.data.kind === "group")).toBe(false);
    expect(drawn.filter((each) => each.group === "edges")).toHaveLength(10);
    expect(classes({ groups: SINGLES, selected: TWIN }, `t:${TWIN}`)).toBe("seed selected");
    expect(classes({ groups: SINGLES, link: [TWIN, ANOMALY] }, edgeId("semantic", TWIN, ANOMALY))).toBe("semantic selected");
  });

  it("leave the names out when they are off, and keep them to show on pointing", () => {
    expect(grouped({ groups: SINGLES, named: false }).find((each) => each.data.id === `t:${TWIN}`)?.data).toMatchObject({ label: "", name: TWIN });
  });

  it("skip a kind the Links filter leaves out, and a group member the graph lacks", () => {
    expect(grouped({ groups: SINGLES, families: ["overlap"] }).filter((each) => each.group === "edges")).toEqual([]);
    expect(grouped({ groups: [{ label: "x", members: ["gone", TWIN] }, { label: "y", members: ["gone"] }] }).map((each) => each.data.id)).toEqual([`t:${TWIN}`]);
    const shared = { a: TWIN, b: ANOMALY, jaccard: 0.4, overlap_coeff: 1, p_value: 0.01, shared: [FACTORY] };
    expect(classes({ groups: SINGLES, graph: { ...GRAPH, edges_overlap: [shared] } }, edgeId("overlap", TWIN, ANOMALY))).toBe("overlap");
  });
});

describe("what lays the graph out again", () => {
  it("is another topic, link or place, and never a mark or a name", () => {
    const drawn = structureOf(aroundElements(AROUND));
    expect(structureOf(aroundElements({ ...AROUND, selected: TWIN, link: [TWIN, ANOMALY], names: new Map() }))).toBe(drawn);
    expect(structureOf(aroundElements({ ...AROUND, links: links.slice(1) }))).not.toBe(drawn);
    expect(structureOf(aroundElements({ ...AROUND, places: { ...places, [TWIN]: { x: 1, y: 0 } } }))).not.toBe(drawn);
    expect(structureOf(grouped({ opened: "all" }))).not.toBe(structureOf(grouped()));
  });
});

describe("the names of the topics", () => {
  const one = (label: string, step: number) => ({ label, step, radius: 9 });

  it("stand away from the chosen topic, which has its own under it", () => {
    const at = { mid: { x: 0, y: 0 }, east: { x: 120, y: 5 }, west: { x: -120, y: 5 }, north: { x: 0, y: -120 }, south: { x: 0, y: 120 } };
    const found = topicNames([one("mid", 0), ...["east", "west", "north", "south"].map((label) => one(label, 1))], at);
    expect(Object.fromEntries([...found].map(([label, { side }]) => [label, side]))).toEqual({ mid: "bottom", east: "right", west: "left", north: "top", south: "bottom" });
  });

  it("take another side where theirs is taken, and are left out where none is free", () => {
    const at = { mid: { x: 0, y: 0 }, east: { x: 120, y: 0 }, beside: { x: 150, y: 0 } };
    expect(topicNames([one("mid", 0), one("east", 1), one("beside", 1)], at).get("east")!.side).not.toBe("right");
    const crowd = Array.from({ length: 49 }, (_, index) => one(`a long name ${index}`, index ? 1 : 0));
    const grid = Object.fromEntries(crowd.map(({ label }, index) => [label, { x: (index % 7) * 20, y: Math.floor(index / 7) * 20 }]));
    const found = topicNames(crowd, grid);
    expect(found.size).toBeLessThan(crowd.length);
  });

  it("are never smaller than can be read, however far the graph is zoomed out", () => {
    expect([textAt(1), textAt(1.25), textAt(0.7), textAt(0.1)]).toEqual([TEXT, TEXT, 14, 20]);
  });
});
