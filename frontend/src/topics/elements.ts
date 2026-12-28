import type { ElementDefinition } from "cytoscape";

import type { GraphTopic, TopicGraph } from "@/api/generated/api/topic-graph";
import type { DiscoverPath, TopicGroup } from "@/api/generated/corpus/discover";

import type { Link, Near, Places } from "./circles";
import { TEXT, type TopicName } from "./names";
import type { Family } from "./query";

// Presentation only: every topic, group, step and path hop here came from a route.
export interface Marks {
  selected: string | null;
  link: readonly string[] | null;
}

export interface Around extends Marks {
  graph: TopicGraph;
  near: readonly Near[];
  links: readonly Link[];
  places: Places;
  text: number;
  names: ReadonlyMap<string, TopicName>;
  path: DiscoverPath | null;
}

export interface Grouped extends Marks {
  graph: TopicGraph;
  families: readonly Family[];
  groups: readonly TopicGroup[];
  opened: "all" | readonly string[];
  named: boolean;
}

export const topicId = (label: string) => `t:${label}`;
export const groupId = (label: string) => `g:${label}`;

export function edgeId(family: string, a: string, b: string): string {
  return `e:${family}:${[a, b].sort().join("|")}`;
}

export const CHOSEN = 15;

export function radiusOf(papers: number): number {
  return 5 + Math.min(12, Math.sqrt(papers) * 0.6);
}

function edgesOf(graph: TopicGraph, family: Family): { a: string; b: string }[] {
  return family === "overlap" ? graph.edges_overlap : graph.edges_semantic;
}

function topicNode(topic: GraphTopic, radius: number, classes: string[], extra: Record<string, unknown> = {}): ElementDefinition {
  return {
    group: "nodes",
    data: { id: topicId(topic.label), name: topic.label, label: topic.label, kind: "topic", papers: topic.members.length, size: radius * 2, text: TEXT, ...extra },
    classes: [topic.origin, ...classes].join(" "),
  };
}

const isLink = (link: readonly string[] | null, a: string, b: string) => link !== null && link.includes(a) && link.includes(b);

function linkEdge(family: Family, a: string, b: string, classes: string[]): ElementDefinition {
  return { group: "edges", data: { id: edgeId(family, a, b), source: topicId(a), target: topicId(b), kind: "link", family, a, b }, classes: [family, ...classes].join(" ") };
}

export function aroundElements({ graph, near, links, places, names, path, text, selected, link }: Around): ElementDefinition[] {
  const byLabel = new Map(graph.topics.map((topic) => [topic.label, topic]));
  const walked = new Set(path?.hops.map((hop) => edgeId(hop.family, hop.a, hop.b)));
  const passed = new Set(path?.hops.flatMap((hop) => [hop.a, hop.b]));
  return [
    ...near.map(({ label, step }) => {
      const topic = byLabel.get(label)!;
      const name = names.get(label);
      const classes = [step ? "" : "chosen", label === selected ? "selected" : "", passed.has(label) ? "path" : "", name ? `side-${name.side}` : "unnamed"].filter(Boolean);
      return { ...topicNode(topic, step ? radiusOf(topic.members.length) : CHOSEN, classes, { label: name?.text ?? "", text }), position: { ...places[label]! } };
    }),
    ...links.map(({ a, b, family }) => linkEdge(family, a, b, [isLink(link, a, b) ? "selected" : "", walked.has(edgeId(family, a, b)) ? "path" : ""].filter(Boolean))),
  ];
}

// Groups follow the cut; a closed group is one box and its edges are bundled, one per group pair and family.
export function groupedElements(drawn: Grouped): ElementDefinition[] {
  const byLabel = new Map(drawn.graph.topics.map((topic) => [topic.label, topic]));
  const owner = new Map<string, string>();
  const out: ElementDefinition[] = [];
  for (const group of drawn.groups) {
    const members = group.members.filter((label) => byLabel.has(label));
    if (!members.length) continue;
    if (members.length > 1 && drawn.opened !== "all" && !drawn.opened.includes(group.label)) {
      const label = `${group.label} · ${members.length}`;
      out.push({ group: "nodes", data: { id: groupId(group.label), label, group: group.label, kind: "group", members, wide: Math.max(120, label.length * 6.5 + 16), text: TEXT }, classes: "group" });
      for (const label of members) owner.set(label, groupId(group.label));
      continue;
    }
    if (members.length > 1) out.push({ group: "nodes", data: { id: groupId(group.label), label: group.label, group: group.label, kind: "box", text: TEXT, size: 0 }, classes: "box" });
    for (const label of members) {
      const topic = byLabel.get(label)!;
      const extra = { ...(members.length > 1 && { parent: groupId(group.label) }), ...(!drawn.named && { label: "" }) };
      out.push(topicNode(topic, radiusOf(topic.members.length), label === drawn.selected ? ["selected"] : [], extra));
      owner.set(label, topicId(label));
    }
  }
  return [...out, ...bundled(drawn, owner)];
}

// One edge per drawn pair and family: between two closed groups or a group and a topic, a bundle counting its edges.
function bundled(drawn: Grouped, owner: Map<string, string>): ElementDefinition[] {
  const edges = new Map<string, ElementDefinition>();
  for (const family of drawn.families) {
    for (const { a, b } of edgesOf(drawn.graph, family)) {
      const [from, to] = [owner.get(a), owner.get(b)];
      if (from === undefined || to === undefined || from === to) continue;
      if (from.startsWith("t:") && to.startsWith("t:")) {
        edges.set(edgeId(family, a, b), linkEdge(family, a, b, isLink(drawn.link, a, b) ? ["selected"] : []));
        continue;
      }
      const id = `b:${family}:${[from, to].sort().join("|")}`;
      const kept = edges.get(id);
      if (kept) kept.data.count = Number(kept.data.count) + 1;
      else edges.set(id, { group: "edges", data: { id, source: from, target: to, kind: "bundle", family, count: 1 }, classes: `${family} bundle` });
    }
  }
  return [...edges.values()];
}

// What a change must lay out afresh: the elements, where they hang and where they stand, never their marks.
export function structureOf(elements: readonly ElementDefinition[]): string {
  return JSON.stringify(elements.map((element) => [element.data.id, element.data.parent, element.position]));
}
