import type { ElementDefinition } from "cytoscape";
import { describe, expect, it, vi } from "vitest";

import type { CitationsNetwork, Paper } from "@/api/generated/corpus/citations";
import { layoutOf } from "@/citations/axes";
import { colourOf, elementsFor, placeable } from "@/citations/elements";
import { CHOSEN, columnFor, namesFor, OTHER } from "@/citations/names";
import { styleOf, TOKENS } from "@/citations/palette";
import { readTokens } from "@/graph/tokens";

import { DATA, HOLM, OVERVIEW } from "./citations-fixture";

const { one, two } = DATA.around;
const JUUL = "W1000000003";

function laid(network: CitationsNetwork) {
  return layoutOf(placeable(network).dated, { width: 1200, height: 600 }, { column: 72, fit: false, stretch: 1 });
}

function drawn(network: CitationsNetwork) {
  const elements = elementsFor(network, laid(network), new Map());
  return { nodes: elements.filter((each) => each.group === "nodes"), edges: elements.filter((each) => each.group === "edges") };
}

function changed(id: string, values: Paper["values"], years: NonNullable<CitationsNetwork["around"]>["years"] = {}): CitationsNetwork {
  return { ...one, papers: one.papers.map((paper) => (paper.id === id ? { ...paper, values } : paper)), around: { ...one.around!, years } };
}

const classesOf = (network: CitationsNetwork, id: string) => String(drawn(network).nodes.find((node) => node.data.paper === id)!.classes).split(" ");

describe("what the citation graph draws", () => {
  it("is each paper in its place, and each link from the cited paper to the one citing it", () => {
    const { nodes, edges } = drawn(one);
    expect(nodes.map((node) => [node.data.paper, node.position])).toEqual(one.papers.map((paper) => [paper.id, laid(one).at[paper.id]]));
    expect(edges.map((edge) => [edge.data.source, edge.data.target])).toEqual(one.edges.map(({ citing, cited }) => [`p:${cited}`, `p:${citing}`]));
    expect(new Set([...nodes, ...edges].map((each) => each.data.id)).size).toBe(nodes.length + edges.length);
  });

  it("tells the papers apart by kind, choice and retraction", () => {
    expect(classesOf(two, OVERVIEW)).toEqual(["corpus", "chosen", "chosen-1"]);
    expect(classesOf(two, HOLM)).toEqual(["external", "chosen", "chosen-2"]);
    expect(classesOf(two, JUUL)).toEqual(["external", "retracted"]);
    expect([0, 5, 6].map(colourOf)).toEqual([1, 6, 1]);
  });

  it("gives a link the colour of the chosen paper, the cited one's between two of them", () => {
    const { edges } = drawn(two);
    for (const [index, { citing, cited }] of two.edges.entries()) {
      const chosen = [OVERVIEW, HOLM].indexOf(cited) < 0 ? citing : cited;
      expect(edges[index]!.classes).toBe(chosen === OVERVIEW ? "from-1" : "from-2");
    }
  });

  it("marks an estimated year and an unknown count, and puts a count below none on none", () => {
    const years = { [HOLM]: { year: 2015, after: 2011, before: 2018 } };
    expect(classesOf(changed(HOLM, {}, years), HOLM)).toEqual(["external", "estimated", "uncounted"]);
    expect(placeable(changed(HOLM, { cited_by_count: -1 }, years)).dated.find((each) => each.id === HOLM)).toEqual({ id: HOLM, year: 2015, count: 0, estimated: true });
    expect(placeable(changed(HOLM, { year: 2017.5 })).dated.find((each) => each.id === HOLM)!.year).toBe(2017);
  });

  it("carries each name on the side it was given", () => {
    const names = new Map([[HOLM, { text: "Holm 2017", above: true, shift: 4 }], [OVERVIEW, { text: OVERVIEW, above: false, shift: 0 }]]);
    const found = (id: string) => elementsFor(one, laid(one), names).find((each) => each.data.paper === id)!;
    expect([found(HOLM).data.label, found(HOLM).data.shift, found(HOLM).classes]).toEqual(["Holm 2017", 4, "external above"]);
    expect(found(OVERVIEW).classes).toBe("corpus chosen chosen-1 below");
    expect(found(JUUL).data).toMatchObject({ label: "", shift: 0 });
  });

  it("leaves out a paper with no year at all, and its links, and names it", () => {
    const network = changed(HOLM, { cited_by_count: 5 });
    expect(placeable(network).undated).toEqual([HOLM]);
    const { nodes, edges } = drawn(network);
    expect(nodes).toHaveLength(one.papers.length - 1);
    expect(edges).toHaveLength(one.edges.length - 1);
  });
});

describe("the links of a whole graph", () => {
  // A year and a count for each of forty papers, the same on every run.
  function crowd(seed: number, chosen: number): CitationsNetwork {
    let state = seed;
    const next = (most: number) => (state = (state * 48271) % 2147483647) % most;
    const papers = Array.from({ length: 40 }, (_, index) => ({ ...one.papers[0]!, id: `p${index}`, kind: "external" as const, values: { year: 2008 + next(16), cited_by_count: Math.floor(1.2 ** next(45)) } }));
    const ids = papers.slice(0, chosen).map((paper) => paper.id);
    const edges = papers.slice(chosen).flatMap(({ id }, index) => {
      const own = ids[index % chosen]!;
      return index % 7 === 0 ? [{ citing: id, cited: own }, { citing: own, cited: id }] : [index % 2 ? { citing: id, cited: own } : { citing: own, cited: id }];
    });
    return { ...one, papers, edges, around: { ...one.around!, chosen: ids, years: {} } } as CitationsNetwork;
  }

  // The straight stretches cytoscape draws between the ends.
  function way(edge: ElementDefinition, at: Record<string, { x: number; y: number }>) {
    const [from, to] = [edge.data.source, edge.data.target].map((id: string) => at[id.slice(2)]!) as [{ x: number; y: number }, { x: number; y: number }];
    const [dx, dy] = [to.x - from.x, to.y - from.y];
    const length = Math.hypot(dx, dy);
    const bends = (edge.data.weights as number[]).map((weight, index) => {
      const aside = edge.data.distances[index] as number;
      return { x: from.x + dx * weight - (dy / length) * aside, y: from.y + dy * weight + (dx / length) * aside };
    });
    const end = (value: string, mark: { x: number; y: number }) => (value.includes("px") ? { x: mark.x + parseFloat(value), y: mark.y + parseFloat(value.split(" ")[1]!) } : mark);
    return [end(edge.data.start, from), ...bends, end(edge.data.end, to)];
  }

  it.each([[1, 72], [2, 72], [3, 72], [1, 56]])("run level or upright and through no other paper, around %i chosen in columns of %i px", (chosen, column) => {
    for (let seed = 1; seed <= 25; seed += 1) {
      const network = crowd(seed * 7919, chosen);
      const layout = layoutOf(placeable(network).dated, { width: 900, height: 600 }, { column, fit: false, stretch: 1 });
      const edges = elementsFor(network, layout, new Map()).filter((each) => each.group === "edges");
      for (const edge of edges) {
        const points = way(edge, layout.at);
        for (const [index, a] of points.slice(0, -1).entries()) {
          const b = points[index + 1]!;
          expect(Math.min(Math.abs(a.x - b.x), Math.abs(a.y - b.y))).toBeLessThan(0.01);
          for (const [id, { x, y }] of Object.entries(layout.at)) {
            if ([edge.data.source, edge.data.target].includes(`p:${id}`)) continue;
            const half = (network.around!.chosen.includes(id) ? CHOSEN : OTHER) / 2;
            const over = x > Math.min(a.x, b.x) - half && x < Math.max(a.x, b.x) + half && y > Math.min(a.y, b.y) - half && y < Math.max(a.y, b.y) + half;
            expect(over, `seed ${seed}: ${edge.data.id} over ${id}`).toBe(false);
          }
        }
      }
    }
  });
});

describe("the names on the citation graph", () => {
  const at = (places: Record<string, { x: number; y: number }>, width = 1000) => ({ ...laid(one), width, height: 600, at: places });
  const named = (names: Record<string, string>) => Object.entries(names).map(([id, name]) => ({ id, name }));

  it("stand above a paper, below one that has something above it, and moved in from the edge", () => {
    const found = namesFor(named({ a: "first_name", b: "under_it", c: "at_the_edge" }), ["a"], at({ a: { x: 300, y: 300 }, b: { x: 300, y: 330 }, c: { x: 4, y: 100 } }));
    expect(found.get("a")).toEqual({ text: "first_name", above: true, shift: 0 });
    expect(found.get("b")!.above).toBe(false);
    expect(found.get("c")!.shift).toBeGreaterThan(20);
  });

  it("leave out one that would cover another, but never the chosen paper's for it", () => {
    const crowd = Object.fromEntries(Array.from({ length: 40 }, (_, index) => [`p${index}`, { x: 300 + (index % 8) * 14, y: 300 + Math.floor(index / 8) * 14 }]));
    const names = named(Object.fromEntries(Object.keys(crowd).map((id) => [id, `a_long_name_${id}`])));
    const found = namesFor(names, ["p39"], at(crowd));
    expect(found.size).toBeLessThan(40);
    expect(found.has("p39")).toBe(true);
  });

  it("stay inside the height, and are not asked for a paper that is not drawn", () => {
    const found = namesFor(named({ a: "at_the_top", gone: "gone" }), [], at({ a: { x: 300, y: 8 } }));
    expect([...found.keys()]).toEqual(["a"]);
    expect(found.get("a")!.above).toBe(false);
  });

  it("make a column as wide as the longest", () => {
    expect(columnFor(["ab", "abcdefghij"])).toBeGreaterThan(columnFor(["ab"]));
    expect(columnFor([])).toBe(10);
  });
});

describe("the look of the citation graph", () => {
  const colour = Object.fromEntries(TOKENS.map((token) => [token, `#${token}`])) as never;
  const sheet = styleOf(colour) as { selector: string; style: Record<string, unknown> }[];
  const styles = (selector: string) => sheet.find((each) => each.selector === selector)!.style;

  it("tells corpus, outside and retracted papers apart by shape as well as colour", () => {
    expect(styles("node.corpus")).toEqual({ shape: "ellipse", "background-color": "#topic-seed" });
    expect(styles("node.external")).toEqual({ shape: "rectangle", "background-color": "#topic-keyword" });
    expect(decodeURIComponent(String(styles("node.retracted")["background-image"]))).toMatch(/^data:image\/svg\+xml;utf8,<svg .*stroke="#background"/);
    expect([styles("node.uncounted")["border-style"], styles("node.estimated")["border-style"]]).toEqual(["dashed", "dashed"]);
    expect(styles("node.estimated")["background-color"]).toBe("#estimated");
    expect(Number(styles("node.chosen").width)).toBeGreaterThan(Number(styles("node").width));
  });

  it("puts one arrow at the citing end, and takes a link's corners from its own data", () => {
    const edge = styles("edge") as Record<string, (each: unknown) => unknown>;
    expect(edge["target-arrow-shape"]).toBe("triangle");
    expect(edge).not.toHaveProperty("source-arrow-shape");
    const data = vi.fn((name: string) => name);
    expect([edge["segment-weights"]!({ data }), edge["segment-distances"]!({ data })]).toEqual(["weights", "distances"]);
  });

  it("takes every colour from the tokens", () => {
    const used = [...JSON.stringify(sheet).replaceAll("%23", "#").matchAll(/#[a-z]+(?:-[a-z0-9]+)*/g)].map((match) => match[0]);
    expect(new Set(used)).toEqual(new Set(TOKENS.map((token) => `#${token}`)));
    expect(JSON.stringify(sheet)).not.toMatch(/rgb|hsl|oklch/);
  });

  it("gives cytoscape no colour it cannot read", () => {
    const pixel = { clearRect: vi.fn(), fillRect: vi.fn(), fillStyle: "", getImageData: () => ({ data: [10, 20, 30, 255] }) };
    vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(pixel as never);
    const colours = (styleOf(readTokens(document.createElement("div"), TOKENS)) as typeof sheet).flatMap(({ style }) => Object.entries(style).filter(([name]) => name.endsWith("color")).map(([, value]) => value));
    expect(colours.length).toBeGreaterThan(15);
    for (const each of colours) expect(each).toMatch(/^rgb\(/);
    vi.restoreAllMocks();
  });
});
