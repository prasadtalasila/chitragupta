import { describe, expect, it } from "vitest";

import { restoreMoves } from "@/layout/restore";
import { clamped, DEFAULTS, MINIMUMS, parseWidth, STRIP, toPercent } from "@/layout/sizes";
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
    expect(DEFAULTS).toEqual({ corpus: 260, list: 260, detail: 320, rail: 280, subway: 260, commands: 260, inspector: 320, agent: 380 });
    expect(MINIMUMS).toEqual({ corpus: 200, list: 200, detail: 240, rail: 200, subway: 200, commands: 200, inspector: 240, agent: 280 });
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

describe("fit", () => {
  it("gives a two-pane screen one handle and no third pane", () => {
    expect(fit(1200, 0, 380)).toBe("wide");
    expect(fit(380 + HANDLE + 380, 0, 380)).toBe("narrow");
    expect(fit(900, 0, 519)).toBe("medium");
    expect(fit(900, 0, 520)).toBe("narrow");
  });

  it("lets a 1200px shell hold a table, the details and the Agent at their defaults", () => {
    expect(fit(1200, DEFAULTS.detail, DEFAULTS.agent)).toBe("wide");
  });

  it("clamps a side pane to its minimum, or to the strip when collapsed", () => {
    expect(clamped("detail", 100, false)).toBe(240);
    expect(clamped("detail", 500, false)).toBe(500);
    expect(clamped("detail", 500, true)).toBe(STRIP);
  });
});

describe("restoreMoves", () => {
  it("moves nothing when the drag left every far panel as it was", () => {
    expect(restoreMoves([260, 798, 380], [260, 578, 600.3], 1)).toEqual([]);
  });

  it("gives a collapsed Corpus its width back from the Agent dragged over it, step before Corpus", () => {
    expect(restoreMoves([56, 260, 742, 380], [56, 40, 380, 962], 2)).toEqual([
      { panel: 2, px: 600 },
      { panel: 1, px: 260 },
    ]);
  });

  it("gives the Agent its width back from the pane before it, left edges first", () => {
    expect(restoreMoves([260, 798, 380], [1018, 380, 40], 0)).toEqual([
      { panel: 0, px: 678 },
      { panel: 1, px: 380 },
    ]);
  });

  it("moves left edges left to right and then right edges right to left", () => {
    expect(restoreMoves([100, 300, 400, 300], [50, 500, 300, 250], 1)).toEqual([
      { panel: 1, px: 450 },
      { panel: 2, px: 300 },
      { panel: 0, px: 100 },
    ]);
  });

  it("takes the Agent's width back from the table when the details collapsed under their own handle", () => {
    expect(restoreMoves([738, 320, 380], [1218, 40, 180], 0)).toEqual([
      { panel: 0, px: 1018 },
      { panel: 1, px: 40 },
    ]);
  });
});
