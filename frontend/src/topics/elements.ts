import type { ElementDefinition } from "cytoscape";

import type { GraphTopic, TopicGraph } from "@/api/generated/api/topic-graph";
import type { DiscoverCompare, DiscoverHops, DiscoverPath, TopicGroup } from "@/api/generated/corpus/discover";

import type { Family } from "./query";

// Presentation only: every topic, group, ring, path hop and bridge here came from a route.
export interface Drawn {
  graph: TopicGraph;
  families: readonly Family[];
  groups: readonly TopicGroup[];
  expanded: readonly string[];
  pins: readonly string[];
  rings: readonly DiscoverHops[];
  open: readonly string[];
  bridges: DiscoverCompare | null;
  path: DiscoverPath | null;
  selected: string | null;
  // The latched topic, or the one under the pointer: its neighbourhood stays bright and the rest dims.
  focus?: string | null;
}

export const topicId = (label: string) => `t:${label}`;
export const groupId = (label: string) => `g:${label}`;
export const paperId = (citekey: string) => `p:${citekey}`;

export function edgeId(family: string, a: string, b: string): string {
  return `e:${family}:${[a, b].sort().join("|")}`;
}

// A topic's ring: the nearest hop any pin's route put it at, 0 for a pin, and null where no pin reached it.
export function ringsOf(pins: readonly string[], rings: readonly DiscoverHops[]): Map<string, number> {
  const found = new Map<string, number>(pins.map((pin) => [pin, 0]));
  for (const answer of rings) {
    for (const ring of answer.rings) {
      for (const topic of ring.topics) found.set(topic.label, Math.min(found.get(topic.label) ?? ring.hop, ring.hop));
    }
  }
  return found;
}

function edgesOf(graph: TopicGraph, family: Family): { a: string; b: string; weight: number }[] {
  return family === "overlap"
    ? graph.edges_overlap.map((edge) => ({ a: edge.a, b: edge.b, weight: edge.shared.length }))
    : graph.edges_semantic.map((edge) => ({ a: edge.a, b: edge.b, weight: edge.similarity }));
}

function topicNode(topic: GraphTopic, classes: string[], extra: Record<string, unknown> = {}): ElementDefinition {
  return {
    group: "nodes",
    data: { id: topicId(topic.label), label: topic.label, kind: "topic", papers: topic.members.length, ...extra },
    classes: [topic.origin, ...classes].join(" "),
  };
}

// Groups follow the cut; a closed group is one box and its edges are bundled, one per group pair and family.
function grouped(drawn: Drawn, marks: (label: string) => string[]): ElementDefinition[] {
  const byLabel = new Map(drawn.graph.topics.map((topic) => [topic.label, topic]));
  const owner = new Map<string, string>();
  const out: ElementDefinition[] = [];
  for (const group of drawn.groups) {
    const members = group.members.filter((label) => byLabel.has(label));
    if (!members.length) continue;
    const opened = members.length === 1 || drawn.expanded.includes(group.label) || members.some((label) => drawn.open.includes(label));
    if (!opened) {
      out.push({ group: "nodes", data: { id: groupId(group.label), label: `${group.label} · ${members.length}`, group: group.label, kind: "group", members }, classes: "group" });
      for (const label of members) owner.set(label, groupId(group.label));
      continue;
    }
    if (members.length > 1) out.push({ group: "nodes", data: { id: groupId(group.label), label: group.label, group: group.label, kind: "box" }, classes: "box" });
    for (const label of members) {
      out.push(topicNode(byLabel.get(label)!, marks(label), members.length > 1 ? { parent: groupId(group.label) } : {}));
      owner.set(label, topicId(label));
    }
  }
  return [...out, ...bundled(drawn, owner)];
}

// One edge per drawn pair and family: between two closed groups or a group and a topic, a bundle counting its edges.
function bundled(drawn: Drawn, owner: Map<string, string>): ElementDefinition[] {
  const bundles = new Map<string, ElementDefinition>();
  for (const family of drawn.families) {
    for (const edge of edgesOf(drawn.graph, family)) {
      const a = owner.get(edge.a);
      const b = owner.get(edge.b);
      if (a === undefined || b === undefined || a === b) continue;
      const bundled = a.startsWith("g:") || b.startsWith("g:");
      const id = bundled ? `b:${family}:${[a, b].sort().join("|")}` : edgeId(family, edge.a, edge.b);
      const kept = bundles.get(id);
      if (kept) kept.data.count = Number(kept.data.count) + 1;
      else bundles.set(id, { group: "edges", data: { id, source: a, target: b, family, count: 1, weight: edge.weight, a: edge.a, b: edge.b }, classes: [family, ...(bundled ? ["bundle"] : [])].join(" ") });
    }
  }
  return [...bundles.values()];
}

// Grouping is suspended while anything is pinned: every topic is drawn, in rings around the pins.
function ringed(drawn: Drawn, marks: (label: string) => string[]): ElementDefinition[] {
  const ring = ringsOf(drawn.pins, drawn.rings);
  const far = Math.max(0, ...ring.values()) + 1;
  const out: ElementDefinition[] = drawn.graph.topics.map((topic) => {
    const at = ring.get(topic.label);
    return topicNode(topic, [...marks(topic.label), ...(at === undefined ? ["context"] : [])], { ring: at ?? far });
  });
  for (const family of drawn.families) {
    for (const edge of edgesOf(drawn.graph, family)) {
      const outside = !ring.has(edge.a) || !ring.has(edge.b);
      out.push({
        group: "edges",
        data: { id: edgeId(family, edge.a, edge.b), source: topicId(edge.a), target: topicId(edge.b), family, count: 1, weight: edge.weight, a: edge.a, b: edge.b },
        classes: [family, ...(outside ? ["context"] : [])].join(" "),
      });
    }
  }
  return out;
}

function papers(drawn: Drawn, shown: Set<string>): ElementDefinition[] {
  const bridged = new Set(drawn.bridges?.bridges.map((paper) => paper.citekey) ?? []);
  const out: ElementDefinition[] = [];
  const seen = new Set<string>();
  for (const topic of drawn.graph.topics.filter((one) => drawn.open.includes(one.label) && shown.has(topicId(one.label)))) {
    for (const member of topic.members) {
      if (!seen.has(member.citekey)) {
        seen.add(member.citekey);
        out.push({
          group: "nodes",
          data: { id: paperId(member.citekey), label: member.citekey, title: member.title, kind: "paper" },
          classes: ["paper", ...(bridged.has(member.citekey) ? ["bridge"] : [])].join(" "),
        });
      }
      out.push({ group: "edges", data: { id: `m:${topic.label}|${member.citekey}`, source: topicId(topic.label), target: paperId(member.citekey) }, classes: "member" });
    }
  }
  return out;
}

function onPath(path: DiscoverPath | null): { nodes: Set<string>; edges: Set<string> } {
  const hops = path?.hops ?? [];
  return {
    nodes: new Set(hops.flatMap((hop) => [hop.a, hop.b])),
    edges: new Set(hops.map((hop) => edgeId(hop.family, hop.a, hop.b))),
  };
}

export function elementsFor(drawn: Drawn): ElementDefinition[] {
  const path = onPath(drawn.path);
  const marks = (label: string) => [
    ...(drawn.pins.includes(label) ? ["pinned"] : []),
    ...(drawn.selected === label ? ["selected"] : []),
    ...(drawn.open.includes(label) ? ["opened"] : []),
    ...(path.nodes.has(label) ? ["path"] : []),
  ];
  const topics = drawn.pins.length ? ringed(drawn, marks) : grouped(drawn, marks);
  for (const element of topics) {
    if (element.group === "edges" && path.edges.has(String(element.data.id))) element.classes = `${element.classes} path`;
  }
  const shown = new Set(topics.map((element) => String(element.data.id)));
  const all = [...topics, ...papers(drawn, shown)];
  return drawn.focus && shown.has(topicId(drawn.focus)) ? dimmed(all, topicId(drawn.focus)) : all;
}

function dimmed(elements: ElementDefinition[], focus: string): ElementDefinition[] {
  const edges = elements.filter((element) => element.group === "edges");
  const near = new Set([focus, ...edges.flatMap((edge) => (edge.data.source === focus ? [String(edge.data.target)] : edge.data.target === focus ? [String(edge.data.source)] : []))]);
  for (const element of elements) {
    const kept = element.group === "edges" ? element.data.source === focus || element.data.target === focus : near.has(String(element.data.id)) || element.data.kind === "box";
    if (!kept) element.classes = `${element.classes} dim`;
  }
  return elements;
}

// What a change must lay out afresh: the elements and where they hang, never their marks.
export function structureOf(elements: readonly ElementDefinition[]): string {
  return JSON.stringify(elements.map((element) => [element.data.id, element.data.parent, element.data.ring]));
}
