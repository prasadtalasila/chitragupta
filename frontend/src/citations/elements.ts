import type { ElementDefinition } from "cytoscape";

import type { CitationsNetwork, Field, Paper } from "@/api/generated/corpus/citations";

import { valueOf } from "./values";

const SMALLEST = 14;
const LARGEST = 44;
const ALIKE = 24;

// The size of a name and the width of a link, before any zoom.
export const TEXT = 11;
export const LINE = 1.5;

export const COUNT = "cited_by_count";
export const RETRACTED = "retracted";

export const nodeId = (paper: string) => `p:${paper}`;
const edgeId = (index: number) => `e:${index}`;

export function declares(fields: readonly Field[], name: string): boolean {
  return fields.some((field) => field.name === name);
}

function countOf(paper: Paper): number | null {
  const count = valueOf(paper, COUNT);
  return typeof count === "number" ? Math.max(0, count) : null;
}

// A log scale, since a few papers have a hundred times the citations of the rest.
function sizer(whole: CitationsNetwork): (paper: Paper) => { size: number; unknown: boolean } {
  if (!declares(whole.fields, COUNT)) return () => ({ size: ALIKE, unknown: false });
  const most = whole.papers.reduce((highest, paper) => Math.max(highest, countOf(paper) ?? 0), 1);
  return (paper) => {
    const count = countOf(paper);
    return { size: SMALLEST + ((LARGEST - SMALLEST) * Math.log1p(count ?? 0)) / Math.log1p(most), unknown: count === null };
  };
}

export function elementsFor(whole: CitationsNetwork): ElementDefinition[] {
  const sized = sizer(whole);
  return [
    ...whole.papers.map((paper) => ({
      group: "nodes" as const,
      data: {
        id: nodeId(paper.id),
        paper: paper.id,
        label: paper.name,
        title: paper.title ?? paper.name,
        kind: paper.kind,
        retracted: valueOf(paper, RETRACTED) === true,
        text: TEXT,
        reader: paper.kind === "corpus" && paper.in_ledger,
        ...sized(paper),
      },
    })),
    ...whole.edges.map((edge, index) => ({ group: "edges" as const, data: { id: edgeId(index), source: nodeId(edge.citing), target: nodeId(edge.cited), line: LINE } })),
  ];
}

// Each element's classes. The paper under the pointer, else the selected one, and its neighbours stay bright.
export function marksFor(whole: CitationsNetwork, shown: CitationsNetwork, selected: string | null, hovered: string | null = null): Map<string, string> {
  const visible = new Set(shown.papers.map((paper) => paper.id));
  const focus = [hovered, selected].find((id) => id !== null && visible.has(id)) ?? null;
  const near = new Set([focus]);
  const lit = (bright: boolean) => (focus === null ? "" : bright ? "near" : "dim");
  const marks = new Map<string, string>();
  for (const [index, { citing, cited }] of whole.edges.entries()) {
    const own = citing === focus || cited === focus;
    if (own) near.add(citing).add(cited);
    marks.set(edgeId(index), lit(own));
  }
  for (const { id } of whole.papers) {
    const classes = [visible.has(id) ? "" : "hidden", lit(near.has(id)), id === selected ? "selected" : ""];
    marks.set(nodeId(id), classes.filter(Boolean).join(" "));
  }
  return marks;
}

// What a change must lay out afresh: the papers and their links, in any order.
export function structureOf(whole: CitationsNetwork): string {
  return JSON.stringify([whole.papers.map((paper) => paper.id).sort(), whole.edges.map((edge) => JSON.stringify([edge.citing, edge.cited])).sort()]);
}
