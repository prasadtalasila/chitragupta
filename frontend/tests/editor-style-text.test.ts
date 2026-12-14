import { describe, expect, it } from "vitest";

import { columnSpan, lineStarts } from "@/editor/columns";
import { fixChanges } from "@/editor/fix";

function fixed(text: string, match: string, replacement: string | null, from = text.indexOf(match)): string {
  const changes = fixChanges(text, from, from + match.length, match, replacement);
  return [...changes].reverse().reduce((done, change) => done.slice(0, change.from) + change.insert + done.slice(change.to), text);
}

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

describe("a fix's text, the same rules as the core's apply_fix", () => {
  it("takes the matched words' place with a replacement", () => {
    expect(fixed("The set is comprised of parts.\n", "is comprised of", "comprises")).toBe("The set comprises parts.\n");
  });

  it("keeps the match's initial capital", () => {
    expect(fixed("Utilize X here.", "Utilize", "use")).toBe("Use X here.");
  });

  it("eats one adjacent space on a removal", () => {
    expect(fixed("This is obviously true.", "obviously", null)).toBe("This is true.");
  });

  it("capitalises the next word when the removal began a sentence", () => {
    expect(fixed("Obviously the sky.", "Obviously", null)).toBe("The sky.");
    expect(fixed("It rains. Obviously the sky is grey.", "Obviously", null)).toBe("It rains. The sky is grey.");
    expect(fixed("😀 Obviously the twin.", "Obviously", null)).toBe("😀 The twin.");
    expect(fixed("Obviously \tthe sky.", "Obviously", null)).toBe("\tThe sky.");
  });

  it("does not capitalise after a word or a comma", () => {
    expect(fixed("Then, Obviously the sky.", "Obviously", null)).toBe("Then, the sky.");
  });

  it("eats the space before a removal at the end of a line", () => {
    expect(fixed("It is true obviously\nnext", "obviously", null)).toBe("It is true\nnext");
  });

  it("works on a later line", () => {
    expect(fixed("First.\n\nThis is obviously true.\n", "obviously", null)).toBe("First.\n\nThis is true.\n");
  });

  it("changes nothing more when the next character has no capital or there is none", () => {
    expect(fixChanges("Obviously 1 is.", 0, 9, "Obviously", null)).toEqual([{ from: 0, to: 10, insert: "" }]);
    expect(fixChanges("Obviously", 0, 9, "Obviously", null)).toEqual([{ from: 0, to: 9, insert: "" }]);
  });
});
