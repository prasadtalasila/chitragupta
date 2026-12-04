import { describe, expect, it } from "vitest";

import { blank, fieldsOf, fromQuery, namedField, placed, problemsOf, toQuery } from "@/commands/fields";

import { SPEC, VIEW } from "./commands-data";

const FIELDS = fieldsOf(SPEC, VIEW);

function field(name: string) {
  return FIELDS.find((found) => found.name === name)!;
}

describe("fieldsOf", () => {
  it("keeps the view's query names in its order, then the route-only ones", () => {
    expect(FIELDS.map((found) => found.name)).toEqual(["draft", "query", "k", "ratio", "check", "unit", "tags", "plain", "book"]);
  });

  it("labels a field by its flag, or a positional one by its query name", () => {
    expect(field("query").label).toBe("Query");
    expect(field("draft").label).toBe("Draft");
    expect(field("plain").help).toBe("");
  });

  it("carries every kind, many, required and choices", () => {
    expect(FIELDS.map((found) => found.kind)).toEqual(["path", "str", "int", "float", "bool", "str", "str", "str", "path"]);
    expect(field("query")).toMatchObject({ many: true, required: true });
    expect(field("draft")).toMatchObject({ many: false, required: true, help: "Path to the draft" });
    expect(field("unit").choices).toEqual(["sentence", "paragraph"]);
    expect(field("k").choices).toBeNull();
  });

  it("hints a literal default, a list default and one from config.toml, and none for an empty or a switch", () => {
    expect(field("k").hint).toBe("Default: 5");
    expect(field("tags").hint).toBe("Default: a, b");
    expect(field("ratio").hint).toBe("Default: from config.toml");
    expect(field("check").hint).toBe("");
    expect(field("draft").hint).toBe("");
    expect(fieldsOf(SPEC, { ...VIEW, fields: { empty: "empty_list" }, only: {} })[0]!.hint).toBe("");
  });

  it("draws a route-only field as an optional path labelled by its name, its reason the hint", () => {
    expect(field("book")).toEqual({
      name: "book",
      label: "Book",
      kind: "path",
      many: false,
      required: false,
      choices: null,
      help: "",
      hint: "The book's rendered book.tex, which the CLI takes as a path.",
    });
  });

  it("draws a repeating parameter the view names single as one value", () => {
    const fields = fieldsOf(SPEC, { ...VIEW, single: ["query"] });
    expect(fields.find((found) => found.name === "query")).toMatchObject({ many: false, required: true });
    expect(blank(fields).query).toBe("");
  });

  it("leaves a required parameter the view names optional to the route", () => {
    const fields = fieldsOf(SPEC, { ...VIEW, optional: ["draft"] });
    expect(fields.find((found) => found.name === "draft")).toMatchObject({ required: false });
    expect(problemsOf(fields, blank(fields))).toEqual({ query: "Query is required." });
  });

  it("refuses a view naming a parameter its spec lacks", () => {
    expect(() => fieldsOf(SPEC, { ...VIEW, fields: { x: "missing" } })).toThrow("review sample has no parameter missing for x.");
  });
});

describe("the query", () => {
  it("starts blank: empty text, one empty item, a switch off", () => {
    expect(blank(FIELDS)).toEqual({ draft: "", query: [""], k: "", ratio: "", check: false, unit: "", tags: [""], plain: "", book: "" });
  });

  it("sends only what was given, in the fixed key order, never a default", () => {
    const values = { ...blank(FIELDS), book: "content/drafts/b", k: "3", query: ["", "twins", " "], draft: "content/drafts/a.md", check: true, plain: "  " };
    const query = toQuery(FIELDS, values);
    expect(Object.keys(query)).toEqual(["draft", "query", "k", "check", "book"]);
    expect(query).toEqual({ draft: "content/drafts/a.md", query: ["twins"], k: "3", check: "true", book: "content/drafts/b" });
    expect(toQuery(FIELDS, blank(FIELDS))).toEqual({});
  });

  it("round-trips through a query, ignoring unknown keys and non-strings", () => {
    const values = { ...blank(FIELDS), draft: "content/drafts/a.md", query: ["one", "two"], unit: "paragraph", check: true };
    const query = toQuery(FIELDS, values);
    expect(fromQuery(FIELDS, { ...query, stray: "x" })).toEqual(values);
    expect(fromQuery(FIELDS, { draft: ["content/drafts/a.md", "content/drafts/b.md"], query: "one", k: null, check: "false" })).toEqual({
      ...blank(FIELDS),
      draft: "content/drafts/a.md",
      query: ["one"],
    });
  });
});

describe("problemsOf", () => {
  it("checks presence and number syntax only", () => {
    expect(problemsOf(FIELDS, blank(FIELDS))).toEqual({ draft: "Draft is required.", query: "Query is required." });
    const values = { ...blank(FIELDS), draft: "x", query: ["q"], k: "2.5", ratio: "abc" };
    expect(problemsOf(FIELDS, values)).toEqual({ k: "K takes a whole number.", ratio: "Ratio takes a number." });
    expect(problemsOf(FIELDS, { ...values, k: " -3 ", ratio: "1e-3" })).toEqual({});
    expect(problemsOf(FIELDS, { ...values, k: "", ratio: ".5" })).toEqual({});
  });
});

describe("namedField", () => {
  const values = { ...blank(FIELDS), draft: "content/drafts/x.txt", query: ["one"] };

  it("finds the field a 422 names, by its name or by its value", () => {
    expect(namedField("Give exactly one of `draft` and `book`.", FIELDS, values)).toBe("draft");
    expect(namedField("`book` is wrong.", FIELDS, values)).toBe("book");
    expect(namedField("`content/drafts/x.txt` is not a draft: a draft's name ends in `.md` or `.tex`.", FIELDS, values)).toBe("draft");
    expect(namedField("`one` is not allowed.", FIELDS, values)).toBe("query");
  });

  it("names none when the sentence names no field", () => {
    expect(namedField("`write` is not a parameter of this route.", FIELDS, values)).toBeNull();
    expect(namedField("No backticks here.", FIELDS, values)).toBeNull();
  });
});

describe("placed", () => {
  const values = { ...blank(FIELDS), draft: "content/drafts/x.txt" };

  it("puts each entry of a list detail under the field its location names", () => {
    expect(placed("k: Input should be a valid integer; draft: Field required", FIELDS, values)).toEqual({
      k: "k: Input should be a valid integer",
      draft: "draft: Field required",
    });
  });

  it("puts a sentence under the field it names, and places none it cannot", () => {
    expect(placed("draft: Field required", FIELDS, values)).toEqual({ draft: "draft: Field required" });
    expect(placed("`content/drafts/x.txt` is not a draft.", FIELDS, values)).toEqual({ draft: "`content/drafts/x.txt` is not a draft." });
    expect(placed("k: Input should be a valid integer; write: Extra inputs are not permitted", FIELDS, values)).toBeNull();
    expect(placed("`write` is not a parameter of this route.", FIELDS, values)).toBeNull();
  });
});
