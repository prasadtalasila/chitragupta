import { describe, expect, it } from "vitest";

import { statusWord } from "@/corpus/labels";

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
});
