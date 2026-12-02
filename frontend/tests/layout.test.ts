import { describe, expect, it } from "vitest";

import { DEFAULTS, MINIMUMS, parseWidth, STRIP, toPercent } from "@/layout/sizes";
import { HANDLE, PAPER_MIN, tierFor } from "@/layout/tiers";

describe("tierFor", () => {
  it.each([
    [1440, "wide"],
    [1200, "wide"],
    [1199, "medium"],
    [900, "medium"],
    [899, "narrow"],
    [375, "narrow"],
  ])("puts the default panes at %ipx in the %s tier", (width, tier) => {
    expect(tierFor(width, DEFAULTS.corpus, DEFAULTS.agent)).toBe(tier);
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
    expect(DEFAULTS).toEqual({ corpus: 260, agent: 380 });
    expect(MINIMUMS).toEqual({ corpus: 200, agent: 280 });
    expect(PAPER_MIN).toBe(380);
    expect(STRIP).toBeLessThan(MINIMUMS.corpus);
  });

  it("turns px into a percentage of the group, clamped to 0..100", () => {
    expect(toPercent(380, 1520)).toBe(25);
    expect(toPercent(3000, 1000)).toBe(100);
    expect(toPercent(380, 0)).toBe(0);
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
