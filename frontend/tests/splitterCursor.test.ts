import { afterEach, describe, expect, it } from "vitest";

import { resetGlobalCursorStyle, setGlobalCursorStyle } from "@/lib/splitterCursor";

describe("the splitter's drag cursor", () => {
  afterEach(resetGlobalCursorStyle);

  it.each([
    ["horizontal", "ew-resize"],
    ["vertical", "ns-resize"],
    ["intersection", "move"],
  ] as const)("marks <html> for a %s drag, with no style element", (state, cursor) => {
    setGlobalCursorStyle(state);
    expect(document.documentElement.dataset.resizeCursor).toBe(cursor);
    expect(document.querySelector("style")).toBeNull();
  });

  it("clears the mark", () => {
    setGlobalCursorStyle("horizontal");
    resetGlobalCursorStyle();
    expect(document.documentElement.dataset.resizeCursor).toBeUndefined();
  });
});
