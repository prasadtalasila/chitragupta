import type { Core } from "cytoscape";

import type { Layout } from "./axes";

const GLIDE = 300;

// The links come back when the papers have arrived: their corners are of the places they end in. The timer is to be
// cleared before the next drawing.
export function glide(cy: Core, before: Layout, after: Layout): number {
  const moved = cy.nodes().filter((node) => {
    const [was, now] = [before.at[node.data("paper")], after.at[node.data("paper")]!];
    return was !== undefined && (was.x !== now.x || was.y !== now.y);
  });
  if (moved.empty()) return 0;
  cy.edges().addClass("waiting");
  moved.forEach((node) => {
    node.position({ ...before.at[node.data("paper")]! });
    node.animate({ position: { ...after.at[node.data("paper")]! } }, { duration: GLIDE });
  });
  // On a slow machine the glide may not be over yet.
  return window.setTimeout(() => {
    cy.nodes().stop(true);
    cy.nodes().forEach((node) => void node.position({ ...after.at[node.data("paper")]! }));
    cy.edges().removeClass("waiting");
  }, GLIDE);
}
