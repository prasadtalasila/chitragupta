import cytoscape, { type Collection, type ElementDefinition, type Position } from "cytoscape";

export type Places = Record<string, Position>;

export interface Placed {
  // The `structureOf` the network these places were laid out for.
  key: string;
  at: Places;
}

// The unlinked papers' grid: a cell holds a paper and its name.
const CELL = { width: 170, height: 60 };
const GAP = 80;
// Names run sideways, so papers need more room across than down.
const WIDEN = 1.5;

function layLinked(linked: Collection): void {
  linked.layout({ name: "circle", animate: false }).run();
  linked
    .layout({
      name: "cose",
      animate: false,
      randomize: false,
      nodeRepulsion: () => 1e6,
      nodeOverlap: 5000,
      idealEdgeLength: () => 90,
      gravity: 0.25,
      // 150 steps, cooled to match, lay 700 papers and 4,000 links out in under 3 s.
      numIter: 150,
      coolingFactor: 0.96,
    })
    .run();
  linked.nodes().positions((node) => ({ x: node.position("x") * WIDEN, y: node.position("y") }));
}

function layUnlinked(alone: Collection, linked: Collection): void {
  const { x1, x2, y2 } = linked.empty() ? { x1: 0, x2: 0, y2: -GAP } : linked.boundingBox();
  const columns = Math.min(alone.length, Math.max(Math.ceil(Math.sqrt(alone.length)), Math.floor((x2 - x1) / CELL.width)));
  const left = (x1 + x2 - (columns - 1) * CELL.width) / 2;
  alone.nodes().positions((_, index) => ({ x: left + (index % columns) * CELL.width, y: y2 + GAP + Math.floor(index / columns) * CELL.height }));
}

// Laid out apart from the page, so the same file gives the same picture whatever the pane's size.
export function placesFor(elements: ElementDefinition[]): Places {
  const cy = cytoscape({ headless: true, styleEnabled: true, elements, style: [{ selector: "node", style: { width: "data(size)", height: "data(size)" } }] });
  const alone = cy.nodes().filter((node) => node.degree(false) === 0);
  const linked = cy.elements().difference(alone).difference(alone.connectedEdges());
  if (linked.nonempty()) layLinked(linked);
  layUnlinked(alone, linked);
  const at = Object.fromEntries(cy.nodes().map((node) => [node.id(), { ...node.position() }]));
  cy.destroy();
  return at;
}
