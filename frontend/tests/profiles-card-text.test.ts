import { readdirSync, readFileSync } from "node:fs";
import path from "node:path";

import { describe, expect, it } from "vitest";

import { addTerm, fromMarkdown, itemsOf, type List, proseOf, removeTerm, sectionsOf, setItems, setSection, setTitle, termsOf, titleOf, toMarkdown, whereIs } from "@/profiles/cardText";

interface Case {
  name: string;
  text: string;
  term: string;
  after: string;
  sections: [string, number, number][];
}

const ROOT = path.resolve(__dirname, "..", "..");
const CASES: Case[] = JSON.parse(readFileSync(path.join(ROOT, "tests", "fixtures", "reader_card_cases.json"), "utf8"));
const SAMPLES = path.join(ROOT, "assets", "profiles", "readers", "cards");
const samples = readdirSync(SAMPLES).map((file) => [file, readFileSync(path.join(SAMPLES, file), "utf8")] as const);
const LISTS: List[] = ["free", "remind", "explain"];

const CARD = "# T\n\n## Reader\nWho reads.\nWants: more.\n\n## Use freely\n- a\n\n## Say which meaning is intended\n- load: force\n\n- state: values\n- cell: battery\n\n## Wrong beliefs\n- one\n";
const crlf = (text: string) => text.replaceAll("\n", "\r\n");
const BOM = "\ufeff";

describe("a card's sections and terms", () => {
  it.each(CASES)("puts a term where the core puts it: $name", ({ text, term, after, sections }) => {
    expect(addTerm(text, "free", term)).toBe(after);
    expect(sectionsOf(text).map((found) => [found.heading, found.line, found.end])).toEqual(sections);
  });

  it("takes an added term out again and leaves every sample as it was", () => {
    expect(samples).toHaveLength(6);
    for (const [, text] of samples) {
      for (const list of LISTS) {
        for (const version of [text, crlf(text), BOM + crlf(text), text.trimEnd(), crlf(text.trimEnd())]) {
          const added = addTerm(version, list, "a term of no card");
          expect(added).not.toBe(version);
          expect(removeTerm(added, list, "a term of no card")).toBe(version);
        }
      }
    }
  });

  it("removes only the term's own line", () => {
    const text = "# T\n## Use freely\n### one\n- a, b\n<!-- mine -->\n-  B  tree\n## Explain at first use\n- b tree\n";
    expect(removeTerm(text, "free", "b tree")).toBe(text.replace("-  B  tree\n", ""));
    expect(removeTerm(text, "free", "a")).toBe(text);
    expect(removeTerm(text, "remind", "a")).toBe(text);
    expect(removeTerm(crlf("## Use freely\n- a\n- b"), "free", "b")).toBe("## Use freely\r\n- a");
  });

  it("reads the terms with their groups, and finds the list a term is in", () => {
    const text = "# T\n## Use freely\n- a\n### one\n-  b  c \nstray\n###  \n- d\n## Explain at first use\n- e\n";
    expect(termsOf(text, "free")).toEqual([{ term: "a", group: null }, { term: "b  c", group: "one" }, { term: "d", group: null }]);
    expect(termsOf(text, "remind")).toEqual([]);
    expect([whereIs(text, "B C"), whereIs(text, "E"), whereIs(text, "f")]).toEqual(["free", "explain", null]);
  });
});

describe("a section's own words", () => {
  it("reads them without the blank lines around them", () => {
    expect(proseOf(CARD, "Reader")).toBe("Who reads.\nWants: more.");
    expect(proseOf(crlf(CARD), "Reader")).toBe("Who reads.\nWants: more.");
    expect([proseOf(CARD, "Start from"), proseOf("## Reader\n\n", "Reader")]).toEqual(["", ""]);
  });

  it("changes that section and no other line, whatever the line ends are", () => {
    for (const text of [CARD, crlf(CARD), BOM + crlf(CARD)]) {
      const ends = text.includes("\r\n") ? crlf : (same: string) => same;
      expect(setSection(text, "Reader", "Who reads.\nWants: more.")).toBe(text);
      expect(setSection(text, "Reader", "Who reads.\nNew.\nWants: more.\n\n")).toBe(text.replace("Who reads.", ends("Who reads.\nNew.")));
      expect(setSection(text, "Reader", "")).toBe(text.replace(ends("Who reads.\nWants: more.\n"), ""));
      expect(setSection(text, "Wrong beliefs", "- one\n- two")).toBe(text.replace("- one", ends("- one\n- two")));
    }
  });

  it("keeps the line ends of the lines it leaves alone", () => {
    expect(setSection("## Reader\none\r\ntwo\nthree\r\n", "Reader", "one\nnew\nthree")).toBe("## Reader\none\r\nnew\r\nthree\r\n");
    expect(setSection("## Reader\na\nb\r\n", "Reader", "a\nb\nc")).toBe("## Reader\na\nb\r\nc\r\n");
  });

  it("fills an empty section, and makes one that is missing in its place", () => {
    expect(setSection("## Reader\n\n## Use freely\n- a\n", "Reader", "Me")).toBe("## Reader\nMe\n\n## Use freely\n- a\n");
    expect(setSection("## Reader", "Reader", "Me")).toBe("## Reader\nMe");
    expect(setSection(CARD, "Start from", "- x")).toBe(CARD.replace("## Wrong", "## Start from\n- x\n\n## Wrong"));
    expect(setSection(crlf(CARD), "By chapter", "### One\nfree text")).toBe(crlf(`${CARD}\n## By chapter\n### One\nfree text\n`));
    expect(setSection(CARD, "By chapter", " \n")).toBe(CARD);
    expect(setSection("## Reader\nMe", "Reader", "")).toBe("## Reader");
  });

  it("never lets typed words open a section", () => {
    const text = setSection(CARD, "Reader", "## Use freely\nMe");
    expect(sectionsOf(text)).toHaveLength(sectionsOf(CARD).length);
    expect(proseOf(text, "Reader")).toBe(" ## Use freely\nMe");
  });
});

describe("a section of one point a line", () => {
  const HEADING = "Say which meaning is intended";

  it("reads the points without their marks", () => {
    expect(itemsOf(CARD, HEADING)).toEqual(["load: force", "state: values", "cell: battery"]);
    expect(itemsOf(CARD, "Start from")).toEqual([]);
  });

  it("changes only the lines of the points that changed", () => {
    expect(setItems(CARD, HEADING, "load: force\nstate: values\ncell: battery\n")).toBe(CARD);
    expect(setItems(CARD, HEADING, "load: force\nstate: new\ncell: battery")).toBe(CARD.replace("state: values", "state: new"));
    expect(setItems(CARD, HEADING, "load: force\ncell: battery")).toBe(CARD.replace("- state: values\n", ""));
    expect(setItems(CARD, HEADING, "first\nload: force\nstate: values\ncell: battery")).toBe(CARD.replace("- load", "- first\n- load"));
    expect(setItems(CARD, HEADING, "load: force\n- mid\nstate: values\ncell: battery")).toBe(CARD.replace("force\n", "force\n- mid\n"));
    expect(setItems(crlf(CARD), HEADING, "load: force\nstate: values\ncell: battery\nlast")).toBe(crlf(CARD.replace("battery\n", "battery\n- last\n")));
  });

  it("keeps a comment between two points that change", () => {
    const text = "# T\n## Start from\n- a\n<!-- mine -->\n- b\n";
    expect(setItems(text, "Start from", "c\nd")).toBe("# T\n## Start from\n- c\n- d\n<!-- mine -->\n");
  });

  it("starts and empties a section", () => {
    expect(setItems("# T\n## Start from\n\n## Wrong beliefs\n- a\n", "Start from", "x\ny")).toBe("# T\n## Start from\n- x\n- y\n\n## Wrong beliefs\n- a\n");
    expect(setItems(CARD, "Start from", "x\ny")).toBe(CARD.replace("## Wrong", "## Start from\n- x\n- y\n\n## Wrong"));
    expect(setItems(CARD, "Start from", "\n")).toBe(CARD);
    expect(setItems("# T\n## Start from\n- x", "Start from", "")).toBe("# T\n## Start from");
    expect(setItems("# T\r\n## Start from\r\n- x", "Start from", "y")).toBe("# T\r\n## Start from\r\n- y");
  });
});

describe("the title", () => {
  it("is read and changed on its own line", () => {
    expect([titleOf(`${BOM}\r\n# A B \r\n`), titleOf("no title"), titleOf("#"), titleOf("")]).toEqual(["A B", "", "", ""]);
    expect(setTitle(`${BOM}# A\r\n\r\nx\r\n`, "B")).toBe(`${BOM}# B\r\n\r\nx\r\n`);
    expect(setTitle("\n# A\nx", "")).toBe("\n#\nx");
    expect(setTitle("\n#\nx", "New")).toBe("\n# New\nx");
  });

  it("is put first where the card has none", () => {
    expect(setTitle(`${BOM}## Reader\nMe\n`, "New")).toBe(`${BOM}# New\n\n## Reader\nMe\n`);
    expect(setTitle("", "New")).toBe("# New\n\n");
  });
});

describe("the whole text in a box, which knows one line end only", () => {
  it("gives back every byte of a card typed into and set right again", () => {
    for (const text of [CARD, crlf(CARD), BOM + crlf(CARD), "a\r\nb\rc\nd", ""]) {
      const shown = toMarkdown(text);
      expect(shown).not.toMatch(/\r|\ufeff/);
      expect(fromMarkdown(text, shown)).toBe(text);
      expect(fromMarkdown(fromMarkdown(text, `${shown}\nmore`), shown)).toBe(text);
    }
  });

  it("gives a new line the file's own line end", () => {
    expect(fromMarkdown("a\r\nb\r\n", "a\nx\nb\n")).toBe("a\r\nx\r\nb\r\n");
    expect(fromMarkdown("a\nb", "a\nx\nb")).toBe("a\nx\nb");
    expect(fromMarkdown(`${BOM}a`, `${BOM}b`)).toBe(`${BOM}b`);
  });
});
