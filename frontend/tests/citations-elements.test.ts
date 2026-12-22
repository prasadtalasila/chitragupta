import { describe, expect, it } from "vitest";

import type { CitationsNetwork } from "@/api/generated/corpus/citations";
import { elementsFor, marksFor, structureOf } from "@/citations/elements";
import { styleOf, TOKENS } from "@/citations/palette";
import { placesFor } from "@/citations/places";

import { ANOMALY, DATA, HOLM, OVERVIEW } from "./citations-fixture";

const { whole, reviews } = DATA;
const JUUL = "W1000000003";
const elements = elementsFor(whole);
const nodes = (found = elements) => found.filter((each) => each.group === "nodes");
const edges = (found = elements) => found.filter((each) => each.group === "edges");
const node = (id: string, found = elements) => found.find((each) => each.data.id === `p:${id}`)!.data;

function counted(count: number): CitationsNetwork {
  const papers = whole.papers.map((paper) => {
    return paper.id === ANOMALY ? { ...paper, values: { ...paper.values, cited_by_count: count } } : paper;
  });
  return { ...whole, papers };
}

function without(...names: string[]): CitationsNetwork {
  return { ...whole, fields: whole.fields.filter((field) => !names.includes(field.name)) };
}

describe("the elements of the citation graph", () => {
  it("are one for each paper and each link, with no ID in both", () => {
    expect([nodes().length, edges().length]).toEqual([11, 25]);
    expect(new Set(elements.map((each) => each.data.id)).size).toBe(36);
    expect(nodes().every((each) => each.data.id!.startsWith("p:"))).toBe(true);
    expect(edges().map((each) => each.data.id)).toEqual(whole.edges.map((_, index) => `e:${index}`));
  });

  it("run from the citing paper to the cited one", () => {
    expect(edges().map((each) => [each.data.source, each.data.target])).toEqual(whole.edges.map((edge) => [`p:${edge.citing}`, `p:${edge.cited}`]));
  });

  it("carry the paper's name, kind, retraction and whether it has a reader page", () => {
    expect(node(HOLM)).toMatchObject({ paper: HOLM, label: "Holm 2017", title: "Shadow Models for Machines (made-up paper)", kind: "external", retracted: false, reader: false });
    expect(node(JUUL).retracted).toBe(true);
    expect(node(OVERVIEW)).toMatchObject({ kind: "corpus", reader: true });
    const papers = whole.papers.map((paper) => ({ ...paper, title: null, in_ledger: false }));
    expect(node(OVERVIEW, elementsFor({ ...whole, papers }))).toMatchObject({ title: OVERVIEW, reader: false });
  });

  it("grow with the citation count on a log scale, an unknown count smallest and marked, unlike a known 0", () => {
    const sizes = [HOLM, "W1000000002", JUUL, "W1000000004", "W1000000005"].map((id) => node(id).size);
    expect(sizes).toEqual([...sizes].sort((a, b) => b - a));
    expect(node(HOLM).size).toBe(44);
    expect(node("W1000000002").size).toBeGreaterThan(30);
    expect(node(ANOMALY)).toMatchObject({ size: 14, unknown: true });
    expect(node(ANOMALY, elementsFor(counted(0)))).toMatchObject({ size: 14, unknown: false });
    const none = { ...whole, papers: whole.papers.map((paper) => ({ ...paper, values: {} })) };
    expect(new Set(nodes(elementsFor(none)).map((each) => each.data.size))).toEqual(new Set([14]));
  });

  it("are one size, none marked unknown, when the file has no such field", () => {
    const plain = nodes(elementsFor(without("cited_by_count")));
    expect(new Set(plain.map((each) => each.data.size)).size).toBe(1);
    expect(plain.some((each) => each.data.unknown)).toBe(false);
  });

  it("have the same structure for the same papers and links in any order, whatever else changed", () => {
    expect(structureOf({ ...counted(5), papers: [...whole.papers].reverse(), edges: [...whole.edges].reverse() })).toBe(structureOf(whole));
    expect(structureOf({ ...whole, edges: whole.edges.slice(1) })).not.toBe(structureOf(whole));
    expect(structureOf({ ...whole, papers: whole.papers.slice(1) })).not.toBe(structureOf(whole));
  });
});

describe("the marks of the citation graph", () => {
  const having = (marks: Map<string, string>, name: string) => [...marks].filter(([, classes]) => classes.split(" ").includes(name)).map(([id]) => id);

  it("hide exactly the papers not shown", () => {
    const kept = new Set(reviews.papers.map((paper) => paper.id));
    const marks = marksFor(whole, reviews, null);
    expect(marks.size).toBe(36);
    expect(having(marks, "hidden").sort()).toEqual(whole.papers.filter((paper) => !kept.has(paper.id)).map((paper) => `p:${paper.id}`).sort());
    expect(new Set(marksFor(whole, whole, null).values())).toEqual(new Set([""]));
  });

  it("dim all but the selected paper, its neighbours and its own links", () => {
    const marks = marksFor(whole, whole, HOLM);
    const citing = whole.edges.filter((edge) => edge.cited === HOLM).map((edge) => `p:${edge.citing}`);
    expect(having(marks, "selected")).toEqual([`p:${HOLM}`]);
    expect(having(marks, "near").filter((id) => id.startsWith("p:")).sort()).toEqual([`p:${HOLM}`, ...citing].sort());
    expect(having(marks, "near").filter((id) => id.startsWith("e:"))).toEqual(whole.edges.flatMap((edge, index) => (edge.cited === HOLM ? [`e:${index}`] : [])));
    expect(having(marks, "near").length + having(marks, "dim").length).toBe(36);
  });

  it("preview the paper under the pointer the same way, the selected one still marked", () => {
    const marks = marksFor(whole, whole, HOLM, ANOMALY);
    expect(having(marks, "near")).toEqual([`p:${ANOMALY}`]);
    expect(having(marks, "selected")).toEqual([`p:${HOLM}`]);
  });

  it("dim nothing for a paper that is not shown", () => {
    const marks = marksFor(whole, reviews, HOLM, ANOMALY);
    expect(having(marks, "dim")).toEqual([]);
    expect(marks.get(`p:${HOLM}`)).toBe("hidden selected");
  });
});

describe("the places of the citation graph", () => {
  it("are the same each time, no two alike, the unlinked papers clear beneath the linked", () => {
    const papers = [...whole.papers, ...Array.from({ length: 6 }, (_, index) => ({ ...whole.papers[0]!, id: `W20000000${index}` }))];
    const places = placesFor(elementsFor({ ...whole, papers }));
    expect(placesFor(elementsFor({ ...whole, papers }))).toEqual(places);
    expect(new Set(Object.values(places).map(({ x, y }) => `${x} ${y}`)).size).toBe(17);
    const linked = new Set(whole.edges.flatMap((edge) => [`p:${edge.citing}`, `p:${edge.cited}`]));
    const heights = (inside: boolean) => Object.entries(places).filter(([id]) => linked.has(id) === inside).map(([, at]) => at.y);
    expect(heights(false)).toHaveLength(7);
    expect(Math.min(...heights(false)) - Math.max(...heights(true))).toBeGreaterThan(60);
  });

  it("are a grid alone for a network with no links, and nothing for no papers", () => {
    const places = Object.values(placesFor(elementsFor({ ...whole, edges: [] })));
    expect(new Set(places.map((at) => at.x)).size).toBe(4);
    expect(new Set(places.map((at) => at.y)).size).toBe(3);
    expect(placesFor([])).toEqual({});
  });
});

describe("the look of the citation graph", () => {
  const colour = Object.fromEntries(TOKENS.map((token) => [token, `#${token}`])) as never;
  const sheet = styleOf(colour) as { selector: string; style: Record<string, unknown> }[];
  const styles = (selector: string) => sheet.find((each) => each.selector === selector)!.style;

  it("tells corpus, outside and retracted papers apart by shape as well as colour", () => {
    expect(styles('node[kind = "corpus"]')).toEqual({ shape: "ellipse", "background-color": "#topic-seed" });
    expect(styles('node[kind = "external"]')).toEqual({ shape: "rectangle", "background-color": "#topic-keyword" });
    const cross = styles("node[?retracted]");
    expect(decodeURIComponent(String(cross["background-image"]))).toMatch(/^data:image\/svg\+xml;utf8,<svg .*stroke="#background"/);
    expect(cross["border-color"]).toBe("#destructive");
    expect(styles("node[?unknown]")["border-style"]).toBe("dashed");
    expect(styles("node.hidden")).toEqual({ display: "none" });
  });

  it("puts the arrow at the cited end", () => {
    expect(styles("edge")["target-arrow-shape"]).toBe("triangle");
    expect(styles("edge")).not.toHaveProperty("source-arrow-shape");
  });

  it("takes every colour from the tokens", () => {
    const used = [...JSON.stringify(sheet).replaceAll("%23", "#").matchAll(/#[a-z-]+/g)].map((match) => match[0]);
    expect(new Set(used)).toEqual(new Set(TOKENS.map((token) => `#${token}`)));
    expect(JSON.stringify(sheet)).not.toMatch(/rgb|hsl|oklch/);
  });
});
