import { undo } from "@codemirror/commands";
import { ensureSyntaxTree } from "@codemirror/language";
import { Transaction } from "@codemirror/state";
import { afterEach, describe, expect, it, vi } from "vitest";

import { cited, type Drawn, drawn, KNOWN } from "./cited-grid";
import { OVERVIEW, SYNC } from "./corpus-data";

vi.mock(import("@codemirror/language"), async (original) => {
  const actual = await original();
  return { ...actual, ensureSyntaxTree: vi.fn(actual.ensureSyntaxTree) };
});

const TEXT = `Twins drift [@${SYNC}].\n\nTwins mirror [@${OVERVIEW}].\n`;
const PLACES = cited(TEXT, [`@${SYNC}`, SYNC, "drift"], [`@${OVERVIEW}`, OVERVIEW, "mirror"]);
const TYPED = `New twins [@${SYNC}].\n\n`;

function read(text = TEXT, places = PLACES, mode: "markdown" | "latex" = "markdown"): Drawn {
  const made = drawn(text, mode);
  made.made.cite(places, KNOWN);
  return made;
}

function at({ made, on }: Drawn, text: string, into = 0) {
  const found = made.citedAt(...on(text, into));
  return found && [found.citekey, found.card];
}

afterEach(() => {
  document.body.innerHTML = "";
  vi.restoreAllMocks();
});

describe("places across a save and a new reading of the cards", () => {
  it("still knows a key was typed after a save, until the places come again", () => {
    const page = read();
    page.insert(0, TYPED);
    page.made.markBase(false);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, null]);
    expect(at(page, "drift [@", 7)).toEqual([SYNC, "drift"]);
    const now = page.made.text();
    page.made.cite(cited(now, [`@${SYNC}`, SYNC, "new"], [`@${SYNC}`, SYNC, "drift"]), KNOWN);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, "new"]);
    expect(at(page, `@${OVERVIEW}`)).toBeNull();
  });

  it("places what was read from disk under unsaved lines, which are still typed", () => {
    const page = drawn(TEXT);
    expect(at(page, `@${SYNC}`)).toBeNull();
    page.insert(0, TYPED);
    page.made.cite(PLACES, KNOWN);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, null]);
    expect(at(page, "drift [@", 7)).toEqual([SYNC, "drift"]);
  });

  it("keeps a card Undo gave back when the same places are sent again", () => {
    const page = read();
    page.insert(TEXT.length, "The end.");
    page.remove(0, TEXT.indexOf("\n"));
    undo(page.view);
    page.made.cite(PLACES, KNOWN);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, "drift"]);
  });

  it("gives back no card from before the places were read of a newer text", () => {
    const page = read();
    page.replace(`Twins drift [@${SYNC}].`, "Gone.");
    page.made.markBase(false);
    page.made.cite([], KNOWN);
    undo(page.view);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, null]);
  });

  it("gives back nothing for a key a change outside the history has deleted", () => {
    const page = read();
    const end = TEXT.indexOf("]");
    page.insert(end, " p. 3");
    page.view.dispatch({ changes: { from: TEXT.indexOf("@"), to: end + 5 }, annotations: Transaction.addToHistory.of(false) });
    undo(page.view);
    expect(page.made.text()).toBe(TEXT.replace(`@${SYNC}`, ""));
    expect(at(page, `@${OVERVIEW}`)).toEqual([OVERVIEW, "mirror"]);
  });

  it("places every key again once the text is back to what is on disk", () => {
    const page = drawn(TEXT);
    page.remove(0, TEXT.length);
    undo(page.view);
    page.made.cite(PLACES, KNOWN);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, "drift"]);
  });

  it("has no places in a buffer kept from before, only keys not checked yet, until they are read after a save", () => {
    const page = read();
    page.made.markBase(true);
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, null]);
    page.made.cite(PLACES, KNOWN);
    page.insert(0, "New. ");
    page.made.markBase(false);
    expect(at(page, `@${OVERVIEW}`)).toEqual([OVERVIEW, null]);
    page.made.cite(cited(page.made.text(), [`@${SYNC}`, SYNC, "drift"]), KNOWN);
    expect([at(page, `@${SYNC}`), at(page, `@${OVERVIEW}`)]).toEqual([[SYNC, "drift"], null]);
  });
});

describe("a key that is no citation", () => {
  it.each([
    ["inline code", `A \`@${SYNC}\` key.`],
    ["a code block", `\`\`\`\n@${SYNC}\n\`\`\``],
    ["a comment", `<!-- @${SYNC} -->`],
    ["a verbatim environment", `\\begin{verbatim}\n@${SYNC}\n\\end{verbatim}`],
    ["an email address", `Write to me@${SYNC} now.`],
  ])("gets nothing in %s, typed or not", (_where, text) => {
    expect(at(read(text, []), `@${SYNC}`, 3)).toBeNull();
    const page = read("", []);
    page.insert(0, text);
    expect(at(page, `@${SYNC}`, 3)).toBeNull();
  });

  it.each([
    ["a comment", `Twins. % \\cite{${SYNC}}`],
    ["\\verb", `\\verb|\\cite{${SYNC}}|`],
    ["a listing", `\\begin{lstlisting}\n\\cite{${SYNC}}\n\\end{lstlisting}`],
    ["another command", `\\label{${SYNC}}`],
  ])("gets nothing in LaTeX's %s, typed or not", (_where, text) => {
    expect(at(read(text, [], "latex"), SYNC, 3)).toBeNull();
    const page = read("", [], "latex");
    page.insert(0, text);
    expect(at(page, SYNC, 3)).toBeNull();
  });

  it("gets nothing outside code either while nobody has typed it", () => {
    const page = read(TEXT, []);
    page.insert(TEXT.indexOf(SYNC) + SYNC.length, " ");
    expect(at(page, `@${SYNC}`)).toBeNull();
  });

  it("gets nothing while the draft is not parsed as far as the key", () => {
    const page = read();
    page.insert(0, TYPED);
    vi.mocked(ensureSyntaxTree).mockReturnValueOnce(null);
    expect(at(page, `@${SYNC}`)).toBeNull();
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, null]);
  });

  it("becomes one when its backticks are deleted", () => {
    const text = `Twins \`@${SYNC}\` drift.`;
    const page = read(text, []);
    const end = text.lastIndexOf("`");
    page.view.dispatch({ changes: [{ from: 6, to: 7 }, { from: end, to: end + 1 }] });
    expect(at(page, `@${SYNC}`)).toEqual([SYNC, null]);
  });
});

describe("the citekeys of a LaTeX draft", () => {
  const TEX = `Twins \\citep[p.~3]{${SYNC}, ${OVERVIEW}} drift.\n`;
  const BOTH = cited(TEX, [SYNC, SYNC, "one"], [OVERVIEW, OVERVIEW, "two"]);

  it("finds each key of one command, and a typed one among them", () => {
    const page = read(TEX, BOTH, "latex");
    page.insert(TEX.indexOf(` ${OVERVIEW}`), " sample_dt_factory_2022,");
    expect([at(page, SYNC), at(page, "sample_dt_factory"), at(page, OVERVIEW)]).toEqual([[SYNC, "one"], ["sample_dt_factory_2022", null], [OVERVIEW, "two"]]);
    expect(at(page, "Twins")).toBeNull();
  });

  it("drops a key typed against, or commented out", () => {
    const page = read(TEX, BOTH, "latex");
    page.replace(`{${SYNC}`, `{x${SYNC}`);
    expect(at(page, SYNC, 2)).toBeNull();
    page.insert(0, "% ");
    expect(at(page, OVERVIEW)).toBeNull();
  });

  it("finds a braced key and a LaTeX command in Markdown", () => {
    const text = `Twins @{${SYNC}} and \\citep{${OVERVIEW}}, 5% off.`;
    const page = read(text, cited(text, [`@{${SYNC}}`, SYNC, "one"], [OVERVIEW, OVERVIEW, "two"]));
    expect([at(page, `@{${SYNC}`), at(page, OVERVIEW)]).toEqual([[SYNC, "one"], [OVERVIEW, "two"]]);
  });
});
