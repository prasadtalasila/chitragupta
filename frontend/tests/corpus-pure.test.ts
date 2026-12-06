import { describe, expect, it } from "vitest";

import { countLine, statusWord } from "@/corpus/labels";

describe("labels", () => {
  it.each([
    ["parsed", "Parsed"],
    ["no_pdf", "No PDF"],
    ["discovered", "Not yet parsed"],
    ["parse_failed", "Parse failed"],
    ["archived", "archived"],
  ])("words the status %s as %s", (status, word) => {
    expect(statusWord(status)).toBe(word);
  });

  it.each([
    [5, 5, "5 papers"],
    [1, 1, "1 paper"],
    [0, 0, "0 papers"],
    [2, 5, "2 of 5 papers"],
    [0, 1, "0 of 1 paper"],
  ])("counts %i shown of %i as %s", (shown, total, line) => {
    expect(countLine(shown, total)).toBe(line);
  });
});
