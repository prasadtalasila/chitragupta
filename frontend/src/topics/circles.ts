import cytoscape, { type Core, type LayoutOptions } from "cytoscape";
import cise from "cytoscape-cise";

import type { TopicGraph } from "@/api/generated/api/topic-graph";

import type { Family } from "./query";

cytoscape.use(cise);

const APART = 30;
// The shortest link from a chosen topic, long enough to be pressed between the two.
const REACH = 90;
const STARTS = 12;
// Room for a topic in a ring.
const SLOT = 50;
// As many topics as CiSE places without a wait.
const MOST = 80;

export interface Point {
  x: number;
  y: number;
}

export interface Near {
  label: string;
  step: number;
}

export interface Link {
  a: string;
  b: string;
  family: Family;
}

type Sized = Near & { radius: number };
type Pair = Pick<Link, "a" | "b">;

export type Places = Record<string, Point>;

const familyEdges = (graph: TopicGraph, family: Family) => (family === "overlap" ? graph.edges_overlap : graph.edges_semantic);

// From one step to the next, and between two chosen topics: the rest would only cross these.
export function linksDrawn(graph: TopicGraph, around: readonly Near[], families: readonly Family[]): Link[] {
  const steps = new Map(around.map(({ label, step }) => [label, step]));
  return families.flatMap((family) =>
    familyEdges(graph, family)
      .filter(({ a, b }) => {
        const [one, other] = [steps.get(a), steps.get(b)];
        return one !== undefined && other !== undefined && (Math.abs(one - other) === 1 || (one === 0 && other === 0));
      })
      .map(({ a, b }) => ({ a, b, family })),
  );
}

// The middle of the circle nearest to all the points, by least squares.
export function centreOf(points: readonly Point[]): Point {
  const mean = (of: (point: Point) => number) => points.reduce((sum, point) => sum + of(point), 0) / points.length;
  const [mx, my] = [mean((point) => point.x), mean((point) => point.y)];
  let [uu, vv, uv, u3, v3] = [0, 0, 0, 0, 0];
  for (const { x, y } of points) {
    const [u, v] = [x - mx, y - my];
    uu += u * u;
    vv += v * v;
    uv += u * v;
    u3 += (u * (u * u + v * v)) / 2;
    v3 += (v * (u * u + v * v)) / 2;
  }
  const spread = uu * vv - uv * uv;
  // On one line there is no such circle.
  if (spread < 1e-6 * (uu + vv) ** 2) return { x: mx, y: my };
  return { x: mx + (u3 * vv - v3 * uv) / spread, y: my + (v3 * uu - u3 * uv) / spread };
}

// Each chosen topic with the ones linked to it alone, in a circle; what several share, or lies further, between them.
function clustersOf(topics: readonly Near[], links: readonly { a: string; b: string }[], chosen: readonly string[]): string[][] {
  const owners = new Map(topics.filter(({ step }) => step === 1).map(({ label }) => [label, new Set<string>()]));
  for (const { a, b } of links) {
    if (chosen.includes(a)) owners.get(b)?.add(a);
    if (chosen.includes(b)) owners.get(a)?.add(b);
  }
  return chosen.map((label) => [label, ...[...owners].filter(([, by]) => by.size === 1 && by.has(label)).map(([one]) => one)]).filter((cluster) => cluster.length > 1);
}

// CiSE draws the circle of a few topics so small that no link can be pressed.
function spread(cy: Core, topics: readonly Near[], chosen: readonly string[]): void {
  const middles = chosen.map((label) => cy.getElementById(label).position());
  const near = topics.filter(({ step }) => step === 1).map(({ label }) => cy.getElementById(label).position());
  const shortest = Math.min(...near.flatMap((at) => middles.map((middle) => Math.hypot(at.x - middle.x, at.y - middle.y))));
  const by = Math.max(1, REACH / Math.max(shortest, 1));
  cy.nodes().positions((node) => ({ x: node.position("x") * by, y: node.position("y") * by }));
}

// How many topics lie on a link between two others.
function covered(places: Places, topics: readonly Sized[], links: readonly Pair[]): number {
  const over = ({ a, b }: Pair) => {
    const [from, to] = [places[a]!, places[b]!];
    const [dx, dy] = [to.x - from.x, to.y - from.y];
    return topics.filter(({ label, radius }) => {
      if (label === a || label === b) return false;
      const at = places[label]!;
      const along = Math.max(0, Math.min(1, ((at.x - from.x) * dx + (at.y - from.y) * dy) / Math.max(dx * dx + dy * dy, 1)));
      return Math.hypot(at.x - from.x - along * dx, at.y - from.y - along * dy) <= radius;
    }).length;
  };
  return links.reduce((sum, link) => sum + over(link), 0);
}

function ring(of: readonly string[], middle: Point, radius: number, from = 0): [string, Point][] {
  return of.map((label, index) => {
    const angle = from + (2 * Math.PI * index) / of.length;
    return [label, { x: middle.x + radius * Math.cos(angle), y: middle.y + radius * Math.sin(angle) }];
  });
}

const radiusFor = (count: number) => (count ? Math.max(REACH, (count * SLOT) / (2 * Math.PI)) : 0);

// Without a search for the best places: each chosen topic in its circle, what they share between them, the rest outside.
function plain(topics: readonly Sized[], chosen: readonly string[], clusters: string[][], turn: number): Places {
  const own = new Map(clusters.map(([label, ...others]) => [label!, others]));
  const held = new Set([...chosen, ...clusters.flat()]);
  const shared = topics.filter(({ label, step }) => step === 1 && !held.has(label)).map(({ label }) => label);
  const further = topics.filter(({ step }) => step > 1).map(({ label }) => label);
  const inner = radiusFor(shared.length);
  const widest = Math.max(...clusters.map((cluster) => radiusFor(cluster.length - 1)), 0);
  const round = chosen.length < 2 ? 0 : Math.max(2.5 * inner, inner + widest + REACH, (widest + REACH / 2) / Math.sin(Math.PI / chosen.length));
  const middles = ring(chosen, { x: 0, y: 0 }, round);
  const placed = [...middles, ...ring(shared, { x: 0, y: 0 }, inner, (2 * Math.PI * turn) / (STARTS * shared.length))];
  for (const [label, middle] of middles) {
    const others = own.get(label) ?? [];
    placed.push(...ring(others, middle, radiusFor(others.length)));
  }
  for (let radius = round + widest + REACH, from = 0; from < further.length; radius += SLOT) {
    const holds = Math.floor((2 * Math.PI * radius) / SLOT);
    placed.push(...ring(further.slice(from, from + holds), { x: 0, y: 0 }, radius));
    from += holds;
  }
  return Object.fromEntries(placed);
}

// CiSE takes seconds for a few hundred topics, with the page standing still. And where every topic is shared it has no
// circle to keep a chosen one off the links of the rest: then the clearest of its own and a few plain ones.
export function circlesOf(topics: readonly Sized[], links: readonly Pair[], chosen: readonly string[]): Places {
  if (!topics.length) return {};
  const clusters = clustersOf(topics, links, chosen);
  if (topics.length > MOST) return plain(topics, chosen, clusters, 0);
  let best = laidOut(topics, links, chosen, clusters);
  if (clusters.length || chosen.length < 2) return best;
  let fewest = covered(best, topics, links);
  for (let turn = 1; turn < STARTS && fewest; turn += 1) {
    const places = plain(topics, chosen, clusters, turn);
    const over = covered(places, topics, links);
    if (over < fewest) [best, fewest] = [places, over];
  }
  return best;
}

function laidOut(topics: readonly Sized[], links: readonly Pair[], chosen: readonly string[], clusters: string[][]): Places {
  const cy = cytoscape({
    headless: true,
    styleEnabled: true,
    style: [{ selector: "node", style: { width: "data(size)", height: "data(size)" } }],
    elements: [...topics.map(({ label, radius }) => ({ data: { id: label, size: radius * 2 } })), ...links.map(({ a, b }, index) => ({ data: { id: `link ${index}`, source: a, target: b } }))],
  });
  // CiSE goes on from where the topics stand, and leaves in one line those that all start at one place: the chosen ones
  // start around the others.
  cy.nodes().positions((node, index) => {
    const at = chosen.indexOf(node.id());
    const [angle, radius] = at < 0 ? [2.4 * index, 120] : [(2 * Math.PI * at) / chosen.length, 300];
    return { x: radius * Math.cos(angle), y: radius * Math.sin(angle) };
  });
  cy.layout({
    name: "cise",
    clusters,
    animate: false,
    randomize: false,
    fit: false,
    nodeSeparation: 28,
    idealInterClusterEdgeLengthCoefficient: 1.2,
    allowNodesInsideCircle: false,
  } as unknown as LayoutOptions).run();
  // CiSE stands a chosen topic on its circle, among the ones around it.
  for (const [label, ...others] of clusters) if (others.length > 2) cy.getElementById(label!).position(centreOf(others.map((other) => cy.getElementById(other).position())));
  spread(cy, topics, chosen);
  // It also drops circles with no link between them far apart, or one over another.
  let x = 0;
  for (const component of cy.elements().components()) {
    const { x1, y1, y2, w } = component.boundingBox();
    component.nodes().forEach((node) => void node.shift({ x: x - x1, y: -(y1 + y2) / 2 }));
    x += w + APART;
  }
  const places = Object.fromEntries(cy.nodes().map((node) => [node.id(), { ...node.position() }]));
  cy.destroy();
  return places;
}

export type NameSide = "top" | "bottom" | "left" | "right";

// Away from the middle of the topic's circle.
export function labelSide(at: Point, centre: Point): NameSide {
  const [dx, dy] = [at.x - centre.x, at.y - centre.y];
  if (Math.abs(dx) > Math.abs(dy)) return dx > 0 ? "right" : "left";
  return dy < 0 ? "top" : "bottom";
}
