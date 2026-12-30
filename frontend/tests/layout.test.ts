import { describe, expect, it } from "vitest";

import { clamped, DEFAULTS, ICON, MINIMUMS, parseWidth, STRIP } from "@/layout/sizes";
import { fit, HANDLE, PAPER_MIN, tierFor } from "@/layout/tiers";

describe("tierFor", () => {
  it.each([
    [1440, "wide"],
    [1200, "wide"],
    [1199, "medium"],
    [900, "medium"],
    [899, "narrow"],
    [375, "narrow"],
  ])("puts the default panes at %ipx in the %s tier", (width, tier) => {
    expect(tierFor(width, DEFAULTS.list, DEFAULTS.agent)).toBe(tier);
  });

  it("drops to two panes when a wide Agent would squeeze the Paper below its minimum", () => {
    const fits = 260 + 700 + 2 * HANDLE + PAPER_MIN;
    expect(tierFor(fits, 260, 700)).toBe("wide");
    expect(tierFor(fits - 1, 260, 700)).toBe("medium");
  });

  it("drops to tabs when the Agent leaves the Paper too little beside it", () => {
    const fits = 700 + HANDLE + PAPER_MIN;
    expect(tierFor(fits, 260, 700)).toBe("medium");
    expect(tierFor(fits - 1, 260, 700)).toBe("narrow");
  });
});

describe("sizes", () => {
  it("holds the defaults, the minimums and a collapsed strip narrower than both", () => {
    expect(DEFAULTS).toEqual({ list: 260, rail: 280, subway: 260, menu: 240, profiles: 240, files: 260, agent: 380 });
    expect(MINIMUMS).toEqual({ list: 200, rail: 200, subway: 200, menu: 200, profiles: 200, files: 200, agent: 280 });
    expect(PAPER_MIN).toBe(380);
    expect(STRIP).toBeLessThan(MINIMUMS.list);
  });

  it.each([
    ["420", 420],
    ["420.6", 421],
    [null, 380],
    ["", 380],
    ["wide", 380],
    ["-5", 380],
    ["Infinity", 380],
  ])("reads a stored width %j as %i", (text, px) => {
    expect(parseWidth(text, 380)).toBe(px);
  });
});

describe("fit", () => {
  it("gives a two-pane screen one handle and no third pane", () => {
    expect(fit(1200, 0, 380)).toBe("wide");
    expect(fit(380 + HANDLE + 380, 0, 380)).toBe("narrow");
    expect(fit(900, 0, 519)).toBe("medium");
    expect(fit(900, 0, 520)).toBe("narrow");
  });

  it("lets a 1200px shell hold the corpus menu, a view and the Agent at their defaults", () => {
    expect(fit(1200, DEFAULTS.menu, DEFAULTS.agent)).toBe("wide");
  });

  it("clamps a side pane to its minimum, or to the strip when collapsed", () => {
    expect(clamped("list", 100, false)).toBe(200);
    expect(clamped("list", 500, false)).toBe(500);
    expect(clamped("list", 500, true)).toBe(STRIP);
    expect(clamped("menu", 500, true)).toBe(ICON);
  });
});
