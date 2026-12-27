import { describe, expect, it } from "vitest";

import type { StyleFinding } from "@/editor/findings";
import { excerptOf } from "@/style/excerpt";
import { rangeOf, nameOf } from "@/style/features";

const TEXT = "# T\nOne \u{1F600} thing\nis here. Two.\n";
const found = (fields: Partial<StyleFinding>) => ({ sentence: { from_line: 2, from_col: 0, to_line: 3, to_col: 8 }, ...fields }) as StyleFinding;

describe("the words of a finding", () => {
  it("are its sentence on one line, parted at the match", () => {
    const from = TEXT.indexOf("thing");
    expect(excerptOf(found({ from, to: from + 5 }), TEXT)).toEqual({ before: "One \u{1F600} ", match: "thing", after: " is here." });
    expect(excerptOf(found({}), TEXT)).toEqual({ before: "One \u{1F600} thing is here.", match: "", after: "" });
  });

  it("are none for a finding about the whole draft, or in a text that has no such line", () => {
    expect([excerptOf({} as StyleFinding, TEXT), excerptOf(found({}), "# T"), excerptOf(found({}), "# T\nOne")]).toEqual([null, null, null]);
  });
});

describe("a measured feature", () => {
  it("shows a feature this page has no name for as the core names it", () => {
    const passive = (low: string, high: string) => rangeOf({ feature: "passive-share", low, high, papers: 3, values: "", repair: "guidance" }, 3);
    expect([passive("0.12", "0.31"), passive("0.00", "0.00"), passive("0.29", "some")]).toEqual(["12% to 31% of all sentences", "0% of all sentences", "29% to some of all sentences"]);
    expect([nameOf("constructor"), rangeOf({ feature: "new-one", low: "1", high: "2", papers: 3, values: "", repair: "guidance" }, 3)]).toEqual(["constructor", "1 to 2"]);
  });
});
