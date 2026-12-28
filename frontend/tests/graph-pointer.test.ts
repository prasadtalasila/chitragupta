import type { Core } from "cytoscape";
import { describe, expect, it, vi } from "vitest";

import { findPointerAfresh } from "@/graph/pointer";

describe("a graph pushed down the page", () => {
  it("has cytoscape look again for where it stands, where it draws at all", () => {
    const invalidateContainerClientCoordsCache = vi.fn();
    findPointerAfresh({ renderer: () => ({ invalidateContainerClientCoordsCache }) } as unknown as Core);
    expect(invalidateContainerClientCoordsCache).toHaveBeenCalledTimes(1);
    expect(() => findPointerAfresh({ renderer: () => ({}) } as unknown as Core)).not.toThrow();
    expect(() => findPointerAfresh(null)).not.toThrow();
  });
});
