import { describe, expect, it } from "vitest";

import { type Choice, lineOf } from "@/paper/pdfChoice";

import { FACTORY, OVERVIEW, PAPERS } from "./paper-dom";

describe("the line under Pick and Ask agent in the PDF", () => {
  it.each<[Choice, string]>([
    [{ state: "nothing" }, "Select text in the PDF first"],
    [{ state: "looking" }, "Finding the passage…"],
    [{ state: "one", index: 1 }, "Matches passage 2 of 3, page 1"],
    [{ state: "several" }, "Select text inside one paragraph"],
    [{ state: "none" }, "This text is not in the parsed paper: copy only"],
    [{ state: "textless" }, "This page has no selectable text"],
    [{ state: "changed" }, "The PDF changed since the last sync: copy only"],
    [{ state: "failed" }, "The passage could not be looked up. Select the text again."],
  ])("for %j is %s", (choice, line) => {
    expect(lineOf(choice, PAPERS[OVERVIEW]!)).toBe(line);
  });

  it("names a whole page as a page", () => {
    expect(lineOf({ state: "one", index: 1 }, PAPERS[FACTORY]!)).toBe("Matches page 2 of 3");
  });
});
