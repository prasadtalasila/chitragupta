import type { ElementDefinition } from "cytoscape";

import type { CitationsNetwork, Field, Paper, YearRange } from "@/api/generated/corpus/citations";

import type { Dated, Layout } from "./axes";
import { cornersOf, type Mark, routeOf } from "./corners";
import { CHOSEN, type Name, OTHER } from "./names";
import { valueOf } from "./values";

export const YEAR = "year";
export const COUNT = "cited_by_count";
export const RETRACTED = "retracted";

// How many colours the chosen papers have before the first one comes round again.
export const COLOURS = 6;

export const nodeId = (paper: string) => `p:${paper}`;
export const colourOf = (index: number) => (index % COLOURS) + 1;

export function declares(fields: readonly Field[], name: string): boolean {
  return fields.some((field) => field.name === name);
}

export function countOf(paper: Paper): number | null {
  const count = valueOf(paper, COUNT);
  return typeof count === "number" ? Math.max(0, count) : null;
}

export function estimateOf(network: CitationsNetwork, paper: string): YearRange | null {
  const years = network.around!.years;
  return Object.hasOwn(years, paper) ? years[paper]! : null;
}

export function yearOf(network: CitationsNetwork, paper: Paper): number | null {
  const year = valueOf(paper, YEAR);
  return typeof year === "number" ? Math.floor(year) : (estimateOf(network, paper.id)?.year ?? null);
}

// The papers that have a place across, and those that cannot be drawn for want of one.
export function placeable(network: CitationsNetwork): { dated: Dated[]; undated: string[] } {
  const dated: Dated[] = [];
  const undated: string[] = [];
  for (const paper of network.papers) {
    const year = yearOf(network, paper);
    if (year === null) undated.push(paper.id);
    else dated.push({ id: paper.id, year, count: countOf(paper), estimated: estimateOf(network, paper.id) !== null });
  }
  return { dated, undated };
}

// Side by side where the links of several chosen papers meet at one neighbour.
function offsetOf(index: number, chosen: number, column: number): number {
  return Math.max(9, Math.min(20, column * 0.42)) + (index - (chosen - 1) / 2) * Math.min(5, column * 0.09);
}

const OUTSIDE = "outside-to-node";
const endpoint = (end: { x: number; y: number } | null) => (end ? `${end.x}px ${end.y}px` : OUTSIDE);

export function elementsFor(network: CitationsNetwork, layout: Layout, names: ReadonlyMap<string, Name>): ElementDefinition[] {
  const { chosen } = network.around!;
  const { at } = layout;
  const nodes = network.papers.filter((paper) => at[paper.id]).map((paper): ElementDefinition => {
    const index = chosen.indexOf(paper.id);
    const name = names.get(paper.id);
    const classes = [
      paper.kind,
      ...(index < 0 ? [] : ["chosen", `chosen-${colourOf(index)}`]),
      ...(estimateOf(network, paper.id) ? ["estimated"] : []),
      ...(countOf(paper) === null ? ["uncounted"] : []),
      ...(valueOf(paper, RETRACTED) === true ? ["retracted"] : []),
      ...(name ? [name.above ? "above" : "below"] : []),
    ];
    return { group: "nodes", data: { id: nodeId(paper.id), paper: paper.id, label: name?.text ?? "", shift: name?.shift ?? 0 }, position: { ...at[paper.id]! }, classes: classes.join(" ") };
  });
  const markOf = (id: string): Mark & { id: string } => ({ id, ...at[id]!, half: (chosen.includes(id) ? CHOSEN : OTHER) / 2 });
  const marks = Object.keys(at).map(markOf);
  // The arrow runs from the cited paper to the paper citing it, in the colour of the chosen one.
  const edges = network.edges.filter(({ citing, cited }) => at[citing] && at[cited]).map(({ citing, cited }): ElementDefinition => {
    const out = chosen.includes(cited);
    const index = chosen.indexOf(out ? cited : citing);
    const [near, far] = out ? [cited, citing] : [citing, cited];
    const turn = at[far]!.x + (out ? -1 : 1) * offsetOf(index, chosen.length, layout.column);
    const { points, end } = routeOf(markOf(near), at[far]!, turn, marks.filter(({ id }) => id !== near && id !== far), layout.height);
    const corners = { ...cornersOf(at[cited]!, at[citing]!, out ? points : points.toReversed()), start: out ? endpoint(end) : OUTSIDE, end: out ? OUTSIDE : endpoint(end) };
    return { group: "edges", data: { id: `e:${JSON.stringify([citing, cited])}`, source: nodeId(cited), target: nodeId(citing), ...corners }, classes: `from-${colourOf(index)}` };
  });
  return [...nodes, ...edges];
}
