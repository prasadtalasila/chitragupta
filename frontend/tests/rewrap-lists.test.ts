import { Text } from "@codemirror/state";
import { describe, expect, it } from "vitest";

import { rewrap } from "@/editor/rewrap";

function applied(text: string, quote: string, insert: string, tex = false): string {
  const from = text.indexOf(quote);
  const doc = Text.of(text.split("\n"));
  const made = rewrap(doc, from, from + quote.length, insert, tex);
  const changes = [{ from, to: from + quote.length, insert: made.insert }, ...made.breaks].sort((one, other) => other.from - one.from);
  return changes.reduce((held, one) => held.slice(0, one.from) + one.insert + held.slice(one.to), text);
}

const rows = (...lines: string[]) => lines.join("\n");
describe("what an accepted suggestion reads as a list or as code", () => {
  it.each(["civil.", "mild)", "vivid.", "civic.", "IIII."])("wraps a paragraph with %s at the start of a line, which is no Roman number", (word) => {
    expect(applied(rows("One old longer four five", `${word} Six`), "old longer", "2")).toBe(rows(`One 2 four five ${word}`, "Six"));
    expect(applied(rows("aaaa bbbb x", "cc"), "x", `c ${word} d`)).toContain(`\n${word}`);
  });

  it.each(["iv.", "xii)", "MCMXCIX.", "c."])("still takes %s for the start of an item", (marker) => {
    const text = rows("One two three four.", `${marker} old five`, "six");
    expect(applied(text, "One two three", "1")).toBe(text.replace("One two three", "1"));
  });

  it.each([
    ["four spaces", rows("Before.", "", "    one old three", "    four", "", "After.")],
    ["a tab", rows("\tone old three", "\tfour")],
    ["its second block", rows("Before.", "", "    first", "", "    one old three", "    four")],
  ])("leaves code indented by %s alone", (_, text) => {
    expect(applied(text, "old", "a much longer thing than that")).toBe(text.replace("old", "a much longer thing than that"));
  });

  it("wraps the second paragraph of a list item, indented as code is", () => {
    const text = rows("1. Item.", "", "    One two three four five", "    six old seven.");
    expect(applied(text, "old", "a longer thing in here")).toBe(rows("1. Item.", "", "    One two three four five", "    six a longer thing in", "    here seven."));
  });
});
