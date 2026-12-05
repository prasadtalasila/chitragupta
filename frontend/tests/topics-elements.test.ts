import { describe, expect, it } from "vitest";

import type { DiscoverCompare, DiscoverGroups, DiscoverHops, DiscoverPath } from "@/api/generated/corpus/discover";
import { type Drawn, edgeId, elementsFor, ringsOf, structureOf } from "@/topics/elements";

import { ANOMALY, ANOMALY_PAPER, DATA, FACTORY, GRAPH, STANDARDS, TWIN } from "./topics-fixture";

const TWO = (DATA.groups["2"] as DiscoverGroups).groups;
const SINGLES = GRAPH.topics.map((topic) => ({ label: topic.label, members: [topic.label] }));
const BASE: Drawn = { graph: GRAPH, families: ["overlap", "semantic"], groups: TWO, expanded: [], pins: [], rings: [], open: [], bridges: null, path: null, selected: null };

function ids(drawn: Partial<Drawn>): string[] {
  return elementsFor({ ...BASE, ...drawn }).map((element) => String(element.data.id));
}

function classes(drawn: Partial<Drawn>, id: string): string {
  return String(elementsFor({ ...BASE, ...drawn }).find((element) => element.data.id === id)?.classes);
}

describe("the canvas's elements", () => {
  it("draw a closed group as one box and bundle its edges, one per group pair and family", () => {
    const drawn = elementsFor(BASE);
    expect(drawn.filter((element) => element.data.kind === "group").map((element) => element.data.label)).toEqual(["topic-0 +1 · 2", "digital twin +2 · 3"]);
    const bundles = drawn.filter((element) => element.group === "edges");
    expect(bundles).toHaveLength(1);
    expect(bundles[0]!.data).toMatchObject({ family: "semantic", count: 6 });
    expect(bundles[0]!.classes).toBe("semantic bundle");
  });

  it("open a group in place inside its box, and keep a bundle to a closed one", () => {
    const drawn = elementsFor({ ...BASE, expanded: ["digital twin +2"] });
    expect(drawn.find((element) => element.data.id === "g:digital twin +2")?.classes).toBe("box");
    expect(drawn.find((element) => element.data.id === `t:${TWIN}`)?.data.parent).toBe("g:digital twin +2");
    expect(drawn.filter((element) => element.group === "edges").every((element) => String(element.classes).includes("bundle") || element.data.source !== element.data.target)).toBe(true);
    expect(drawn.filter((element) => String(element.classes).includes("bundle")).map((element) => element.data.count)).toEqual([2, 2, 2]);
  });

  it("draw a lone topic without a box, and edges between open topics one by one", () => {
    const drawn = elementsFor({ ...BASE, groups: SINGLES, selected: TWIN });
    expect(drawn.some((element) => element.data.kind === "box" || element.data.kind === "group")).toBe(false);
    expect(drawn.filter((element) => element.group === "edges")).toHaveLength(10);
    expect(classes({ groups: SINGLES, selected: TWIN }, `t:${TWIN}`)).toBe("seed selected");
  });

  it("skip a family the Edges choice leaves out, and a group member the graph lacks", () => {
    expect(ids({ groups: SINGLES, families: ["overlap"] }).filter((id) => id.startsWith("e:"))).toEqual([]);
    expect(ids({ groups: [{ label: "x", members: ["gone", TWIN] }, { label: "y", members: ["gone"] }] })).toEqual([`t:${TWIN}`]);
  });

  it("draw an overlap edge solid and weigh it by its shared papers", () => {
    const shared = { a: TWIN, b: ANOMALY, jaccard: 0.4, overlap_coeff: 1, p_value: 0.01, shared: [FACTORY, ANOMALY_PAPER] };
    const drawn = elementsFor({ ...BASE, groups: SINGLES, graph: { ...GRAPH, edges_overlap: [shared] } });
    expect(drawn.find((element) => element.data.id === edgeId("overlap", TWIN, ANOMALY))).toMatchObject({ data: { weight: 2, family: "overlap" }, classes: "overlap" });
  });

  it("take a topic's ring from the nearest pin's route", () => {
    const rings = ringsOf([TWIN], [DATA.hops[TWIN] as DiscoverHops, { ...(DATA.hops[ANOMALY] as DiscoverHops), rings: [{ hop: 2, topics: [{ label: "topic-0" }, { label: TWIN }] }] }]);
    expect(rings.get(TWIN)).toBe(0);
    expect(rings.get("topic-0")).toBe(1);
    expect(rings.get(STANDARDS)).toBe(1);
  });

  it("draw every topic in rings while one is pinned, dimming what no pin reached", () => {
    const rings = [{ ...(DATA.hops[TWIN] as DiscoverHops), rings: [{ hop: 1, topics: [{ label: ANOMALY }] }] }];
    const drawn = elementsFor({ ...BASE, pins: [TWIN], rings });
    const node = (label: string) => drawn.find((element) => element.data.id === `t:${label}`)!;
    expect(node(TWIN).data.ring).toBe(0);
    expect(node(TWIN).classes).toBe("seed pinned");
    expect(node(ANOMALY).data.ring).toBe(1);
    expect(node("topic-0")).toMatchObject({ data: { ring: 2 }, classes: "emergent context" });
    expect(drawn.find((element) => element.data.id === edgeId("semantic", TWIN, ANOMALY))?.classes).toBe("semantic");
    expect(drawn.find((element) => element.data.id === edgeId("semantic", TWIN, "topic-0"))?.classes).toBe("semantic context");
    expect(elementsFor({ ...BASE, pins: [TWIN], families: ["overlap"] }).filter((element) => element.group === "edges")).toEqual([]);
  });

  it("mark the hops of a path the route walked", () => {
    const path = DATA.pathSemantic as DiscoverPath;
    expect(classes({ pins: [TWIN, STANDARDS], path }, edgeId("semantic", TWIN, STANDARDS))).toBe("semantic path");
    expect(classes({ pins: [TWIN, STANDARDS], path }, `t:${STANDARDS}`)).toBe("seed pinned path");
    expect(classes({ pins: [TWIN, STANDARDS], path: DATA.pathOverlap as DiscoverPath }, edgeId("semantic", TWIN, STANDARDS))).toBe("semantic");
  });

  it("draw an opened topic's papers once each, a paper the compare route names as a bridge marked", () => {
    const drawn = elementsFor({ ...BASE, groups: SINGLES, open: [TWIN, ANOMALY], bridges: DATA.compare as DiscoverCompare });
    const papers = drawn.filter((element) => element.data.kind === "paper");
    expect(papers.map((paper) => paper.data.label).sort()).toEqual(["sample_dt_factory_2022", "sample_dt_overview_2024", "sample_dt_sync_2023", "sample_ml_anomaly_2023", "sample_std_interop_2021"]);
    expect(papers.find((paper) => paper.data.label === FACTORY)?.classes).toBe("paper bridge");
    expect(papers.find((paper) => paper.data.label === "sample_dt_sync_2023")?.classes).toBe("paper");
    expect(drawn.filter((element) => element.data.id === `m:${ANOMALY}|${ANOMALY_PAPER}`)).toHaveLength(1);
    expect(classes({ groups: SINGLES, open: [TWIN] }, `t:${TWIN}`)).toBe("seed opened");
  });

  it("open the group an opened topic sits in, and draw no papers for a topic the graph does not show", () => {
    expect(ids({ open: [TWIN] })).toContain(`t:${TWIN}`);
    expect(ids({ open: [TWIN], graph: { ...GRAPH, topics: GRAPH.topics.filter((topic) => topic.label !== TWIN) } }).some((id) => id.startsWith("p:"))).toBe(false);
  });
});

describe("the latched or hovered topic's neighbourhood", () => {
  it("stays bright while the rest dims, boxes kept", () => {
    const drawn = elementsFor({ ...BASE, groups: SINGLES, focus: "topic-0", graph: { ...GRAPH, edges_semantic: GRAPH.edges_semantic.filter((edge) => edge.a === "topic-0" || edge.b === "topic-0").slice(0, 1) } });
    const dim = drawn.filter((element) => String(element.classes).includes("dim")).map((element) => element.data.id);
    const near = GRAPH.edges_semantic.filter((edge) => edge.a === "topic-0" || edge.b === "topic-0")[0]!;
    const other = near.a === "topic-0" ? near.b : near.a;
    expect(dim).toEqual(GRAPH.topics.map((topic) => `t:${topic.label}`).filter((id) => id !== "t:topic-0" && id !== `t:${other}`));
    const boxed = elementsFor({ ...BASE, expanded: ["digital twin +2"], focus: TWIN });
    expect(boxed.find((element) => element.data.id === "g:digital twin +2")?.classes).toBe("box");
    expect(boxed.find((element) => element.data.id === `t:${TWIN}`)?.classes).toBe("seed");
  });

  it("dims nothing for a topic the canvas does not draw", () => {
    expect(elementsFor({ ...BASE, focus: TWIN }).some((element) => String(element.classes).includes("dim"))).toBe(false);
  });

  it("changes the structure only when an element or where it hangs does", () => {
    const one = elementsFor({ ...BASE, groups: SINGLES });
    expect(structureOf(one)).toBe(structureOf(elementsFor({ ...BASE, groups: SINGLES, selected: TWIN, focus: TWIN })));
    expect(structureOf(one)).not.toBe(structureOf(elementsFor(BASE)));
  });
});
