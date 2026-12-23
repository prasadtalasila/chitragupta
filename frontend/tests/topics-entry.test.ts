import { describe, expect, it } from "vitest";

import { piecesOf } from "@/topics/entry";

describe("piecesOf", () => {
  it("draws the starred part as italic, without its stars", () => {
    expect(piecesOf('A. Author, "A title," *A Venue*, 2023.')).toEqual([
      { text: 'A. Author, "A title," ', italic: false },
      { text: "A Venue", italic: true },
      { text: ", 2023.", italic: false },
    ]);
  });

  it("starts with a starred title, and keeps an escaped character as itself", () => {
    expect(piecesOf("*A \\*star\\* and \\[brackets\\]*, 2\\*3.")).toEqual([
      { text: "A *star* and [brackets]", italic: true },
      { text: ", 2*3.", italic: false },
    ]);
  });
});
