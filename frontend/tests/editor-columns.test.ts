import { describe, expect, it } from "vitest";

import { columnSpan, lineStarts } from "@/editor/columns";

describe("Vale's columns", () => {
  it("count code points from 1, so an emoji earlier on the line moves the editor's offset by two units", () => {
    const text = "# Title\n😀 Obviously the twin.\n";
    const starts = lineStarts(text);
    expect(starts).toEqual([0, 8, 31]);
    const span = columnSpan(text, starts, 2, 3, 11)!;
    expect(text.slice(span.from, span.to)).toBe("Obviously");
  });

  it("clamp a column past the end of its line, and give no span for a line the text lacks", () => {
    const text = "ab\ncd";
    expect(columnSpan(text, lineStarts(text), 1, 2, 9)).toEqual({ from: 1, to: 2 });
    expect(columnSpan(text, lineStarts(text), 2, 2, 9)).toEqual({ from: 4, to: 5 });
    expect(columnSpan(text, lineStarts(text), 3, 1, 1)).toBeNull();
  });
});
