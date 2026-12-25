import { describe, expect, it } from "vitest";

import { compact, ended, full, harnessName, INCLUDES_EARLIER, menuTotal, plural, share, total } from "@/tokens/format";

import { BY_DRAFT, tokensAnswer, tokensRow } from "./tokens-data";

describe("the token figures", () => {
  it("writes counts compact to three figures, or in full with separators", () => {
    expect([0, 999, 1000, 9000, 52000, 116000, 3643765, 12400000, 2.5e9].map(compact)).toEqual(["0", "999", "1.00k", "9.00k", "52.0k", "116k", "3.64M", "12.4M", "2.50B"]);
    expect(full(2873479)).toBe("2,873,479");
    expect([999_499, 999_500, 999_999, 1_000_000, 999_499_999, 999_999_999, 999_999_999_999].map(compact)).toEqual(["999k", "1.00M", "1.00M", "1.00M", "999M", "1.00B", "1000B"]);
  });

  it("marks a lower bound, and gives the output's share of the total", () => {
    expect(total(tokensRow("a", { total: 3643765, lower_bound: true }), compact)).toBe("≥ 3.64M");
    expect(total(tokensRow("a", { total: 387016 }), full)).toBe("387,016");
    expect(total(tokensRow("a", { total: 5, lower_bound: true, includes_earlier: true }), full)).toBe("≥ 5 *");
    expect(total(tokensRow("a", { total: 5, includes_earlier: true }), full, false)).toBe("5");
    expect(INCLUDES_EARLIER.startsWith("* ")).toBe(true);
    expect(total(tokensRow("a", { total: 5, includes_earlier: true, subagents_unknown: true }), full)).toBe("5 * †");
    expect(share(tokensRow("all", { output: 52000, total: 3643765 }))).toBe("1%");
    expect(share(tokensRow("all", { output: 1, total: 400 }))).toBe("<1%");
    expect(share(tokensRow("all"))).toBeNull();
  });

  it("names the harnesses and shows when a session ended", () => {
    expect(["claude-code", "codex", "opencode", "other"].map(harnessName)).toEqual(["Claude Code", "Codex", "OpenCode", "other"]);
    expect(harnessName(null)).toBe("");
    expect(ended("2026-12-11T14:31:07Z")).toBe("2026-12-11 14:31");
    expect(ended(null)).toBe("");
    expect([plural(1, "harness", "harnesses"), plural(2, "harness", "harnesses")]).toEqual(["1 harness", "2 harnesses"]);
  });

  it("gives a menu its total only once the log has rows for it", () => {
    expect(menuTotal(BY_DRAFT)).toBe("≥ 9.40M");
    expect(menuTotal({ ...BY_DRAFT, summary: { ...BY_DRAFT.summary, includes_earlier: true } })).toBe("≥ 9.40M");
    expect(menuTotal(tokensAnswer({ unattributed: tokensRow("unattributed", { total: 5 }), summary: tokensRow("all", { total: 5 }), lines: 2 }))).toBe("5");
    expect(menuTotal(tokensAnswer({ lines: 4 }))).toBeUndefined();
    expect(menuTotal(tokensAnswer({ rows: BY_DRAFT.rows }))).toBeUndefined();
    expect(menuTotal(null)).toBeUndefined();
  });
});
