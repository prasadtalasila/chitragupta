import type { Core } from "cytoscape";

// cytoscape keeps where its container stood on the page, and learns of a new size but not of a new place: a chip or a
// message above the graph pushes it down, and a press would land beside what it was aimed at.
export function findPointerAfresh(cy: Core | null): void {
  (cy as unknown as { renderer(): { invalidateContainerClientCoordsCache?(): void } } | null)?.renderer().invalidateContainerClientCoordsCache?.();
}
