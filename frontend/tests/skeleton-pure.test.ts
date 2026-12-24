import { describe, expect, it } from "vitest";

import { addPoint, keepUncited } from "@/cards/skeleton/edits";
import { headingKey, itemsOf, pointsIn, wordsOf } from "@/skeleton/rows";
import { renameInText } from "@/skeleton/renameInText";

import { BARE, CLAIM, LOOP, MISMATCH, point, points, SYNC, TEXT, VALUE } from "./skeleton-data";

describe("what there is to settle", () => {
  it("is one item for each thing the core reports, where the core says it is", () => {
    const items = itemsOf(points(), []);
    expect(items.map(({ kind, id, line, last }) => [kind, id, line, last])).toEqual([
      ["claim", "claim:12", 12, 12],
      ["pick", "pick:14", 14, 14],
      ["reworded", "0a1b2c3d", 16, 17],
      ["support", "support:21", 21, 21],
      ["unread", "unread:19", 19, 19],
      ["heading", "heading:The age", 7, 7],
      ["objective", "objective:1", 5, 5],
    ]);
  });

  it("leaves out a pair of headings left as they are, and has no line for one nothing is like", () => {
    const alone = { ...MISMATCH, draft: null, line: null, reason: "no_match" as const };
    const items = itemsOf(points({ heading_mismatches: [MISMATCH, alone] }), [headingKey(MISMATCH)]).filter(({ kind }) => kind === "heading");
    expect(items).toEqual([{ kind: "heading", id: "heading:The age", line: 0, last: 0, mismatch: alone }]);
  });

  it("counts points alone and says any other entry with its marker's words", () => {
    expect(pointsIn(points())).toBe(3);
    expect([VALUE, CLAIM, point("The levels.", 1, { kind: "figure" })].map(wordsOf)).toEqual([VALUE.text, CLAIM.text, "Figure idea: The levels."]);
  });
});

describe("the edits a card makes", () => {
  it("keeps a claim or a bare point as one that says it has no source", () => {
    expect(keepUncited(`**Not grounded:** ${CLAIM.text}`)).toBe(`**Point:** ${CLAIM.text}\n(uncited)`);
    expect(keepUncited(`\\textbf{Point:} ${BARE.text}\nIt holds.\n`)).toBe(`\\textbf{Point:} ${BARE.text}\nIt holds. (uncited)`);
  });

  it("starts a point that quotes and cites the pick, the cursor where its words go", () => {
    const pick = { line: 1, citekey: SYNC, page: 1, words: LOOP, heading: null, digest: null };
    expect(addPoint(pick, false)).toEqual({ text: `**Point:** \n“${LOOP}” [@${SYNC}, p. 1].`, caret: 11 });
    expect(addPoint(pick, true).text).toBe(`\\textbf{Point:} \n\`\`${LOOP}'' \\citep[p.~1]{${SYNC}}.`);
    expect(addPoint({ ...pick, words: "a 50% drop & 3_b {x} \\ ~^ #1 $2" }, true).text).toBe(
      `\\textbf{Point:} \n\`\`a 50\\% drop \\& 3\\_b \\{x\\} \\textbackslash{} \\textasciitilde{}\\textasciicircum{} \\#1 \\$2'' \\citep[p.~1]{${SYNC}}.`,
    );
    expect(addPoint({ ...pick, words: "a 50% drop" }, false).text).toContain("“a 50% drop”");
    expect(addPoint({ ...pick, page: null, words: "" }, false).text).toBe(`**Point:** \n[@${SYNC}].`);
  });

  it("renames the draft's heading where the core read it, or where it has moved to", () => {
    expect(renameInText(TEXT, MISMATCH)).toBe(TEXT.replace("## How old", "## The age"));
    expect(renameInText("## New\n\n\\section{How old}\n", MISMATCH)).toBe("## New\n\n\\section{The age}\n");
    expect(renameInText("How old is it\n", MISMATCH)).toBeNull();
  });
});
