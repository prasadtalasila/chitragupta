import { describe, expect, it } from "vitest";

import { GENRES } from "@/landing/genres";
import { OVERVIEW, SYNC } from "./landing-data";
import { allBlockers, blankForm, blankRow, blockers, type NewDraftForm, requestBody } from "@/landing/new/newDraft";
import { OTHER } from "@/lib/languages";

const SURVEY = GENRES[0]!;
const DIGEST = GENRES[5]!;
const TUTORIAL = GENRES.find((genre) => genre.id === "tutorial")!;

function form(changes: Partial<NewDraftForm> = {}): NewDraftForm {
  return { ...blankForm(), title: "Twins", file: "content/drafts/twins.md", ...changes };
}

describe("genre flags", () => {
  it("offers figures to survey, thesis and textbook only, and a learnt style to all but a digest", () => {
    expect(GENRES.filter((genre) => genre.figures).map((genre) => genre.id)).toEqual(["survey", "thesis-chapter", "textbook-chapter"]);
    expect(GENRES.filter((genre) => !genre.style).map((genre) => genre.id)).toEqual(["digest"]);
  });
});

describe("requestBody", () => {
  it("sends only the basics for Simple", () => {
    const simple = form({ topic: " Sync ", reader: " ", card: "ece-me", covers: "ignored", language: OTHER, otherLanguage: "x y", sections: [{ heading: "A", brief: "b", claims: "", queries: "" }], styleOn: true, stylePicks: [{ kind: "paper", citekey: OVERVIEW }], figures: true });
    expect(requestBody(simple, SURVEY)).toEqual({ draft: "content/drafts/twins.md", genre: "survey", title: "Twins", topic: "Sync" });
  });

  it("sends the reader's own text for Simple, and nothing else of the scope", () => {
    const simple = form({ reader: " Technicians at a wind farm. ", card: "ece-me", covers: "ignored", keyTerms: "twin" });
    expect(requestBody(simple, SURVEY)).toEqual({ draft: "content/drafts/twins.md", genre: "survey", title: "Twins", scope: { reader: "Technicians at a wind farm." } });
  });

  it("sends the card with Advanced alone, and the text beside it", () => {
    const both = form({ advanced: true, reader: "Technicians", card: "ece-me" });
    expect(requestBody(both, SURVEY).scope).toEqual({ reader: "Technicians", card: "ece-me" });
    expect(requestBody({ ...both, reader: "" }, SURVEY).scope).toEqual({ card: "ece-me" });
    expect(requestBody({ ...both, reader: "", card: "" }, SURVEY)).not.toHaveProperty("scope");
  });

  it("maps every Advanced field", () => {
    const advanced = form({
      advanced: true,
      topic: "Sync",
      reader: "Engineers",
      covers: "A",
      doesNotCover: "B",
      language: "en-GB",
      condition: "c",
      consequence: "d",
      question: "q",
      keyTerms: "twin\n\n shadow \n",
      objections: "Too broad | Model types\nNo section",
      sections: [
        { heading: " Model types ", brief: " b ", claims: "one\n\ntwo", queries: "q1\nq2\n" },
        { heading: "", brief: "", claims: "", queries: "" },
      ],
      figures: true,
    });
    expect(requestBody(advanced, SURVEY)).toEqual({
      draft: "content/drafts/twins.md",
      genre: "survey",
      title: "Twins",
      topic: "Sync",
      scope: {
        reader: "Engineers",
        covers: "A",
        does_not_cover: "B",
        language: "en-GB",
        condition: "c",
        consequence: "d",
        question: "q",
        key_terms: ["twin", "shadow"],
        objections: [["Too broad", "Model types"], ["No section", ""]],
      },
      sections: [{ heading: "Model types", brief: "b", claims: ["one", "two"], queries: ["q1", "q2"] }],
      figure_conventions: true,
    });
  });

  it("leaves out an empty scope, no sections and a title-only topic", () => {
    expect(requestBody(form({ advanced: true }), SURVEY)).toEqual({ draft: "content/drafts/twins.md", genre: "survey", title: "Twins" });
  });

  it("sends the style as the picked source", () => {
    const base = form({ advanced: true, styleOn: true });
    const stylePicks: NewDraftForm["stylePicks"] = [{ kind: "collection", slug: "twins.ops", name: "Twins / Operations", spec: 'collection "Twins / Operations"' }, { kind: "paper", citekey: OVERVIEW }, { kind: "paper", citekey: SYNC }];
    expect(requestBody({ ...base, stylePicks }, SURVEY).style_from).toEqual(['collection "Twins / Operations"', OVERVIEW, SYNC]);
    const like = requestBody({ ...base, styleMode: "draft", styleDraft: "content/drafts/x.md" }, SURVEY);
    expect([like.style_from, like.style_like]).toEqual([undefined, "content/drafts/x.md"]);
  });

  it("drops the style and the figures a genre does not take", () => {
    const body = requestBody(form({ advanced: true, styleOn: true, stylePicks: [{ kind: "paper", citekey: OVERVIEW }], figures: true }), DIGEST);
    expect(body).toEqual({ draft: "content/drafts/twins.md", genre: "digest", title: "Twins" });
    expect(requestBody(form({ advanced: true, figures: true }), TUTORIAL).figure_conventions).toBeUndefined();
  });
});

describe("blockers", () => {
  it("names an empty title and an empty file", () => {
    expect(blockers(blankForm(), SURVEY, 1)).toEqual(["Title is empty: give the draft a title", "File is empty: give the draft a path"]);
    expect(blockers(form({ file: "  " }), SURVEY, 1)).toEqual(["File is empty: give the draft a path"]);
    expect(blockers(form(), SURVEY, 1)).toEqual([]);
  });

  it("has nothing to say about the scope and argument steps", () => {
    expect(blockers(blankForm(), SURVEY, 2)).toEqual([]);
    expect(blockers(blankForm(), SURVEY, 3)).toEqual([]);
  });

  it("names a section with no brief, claim or query, and one with no heading", () => {
    const sections = [
      { heading: "Model types", brief: " ", claims: "", queries: "\n" },
      { heading: "", brief: "x", claims: "", queries: "" },
      { heading: "Only queries", brief: "", claims: "", queries: "q" },
      { heading: "", brief: "", claims: "", queries: "" },
    ];
    expect(blockers(form({ sections }), SURVEY, 4)).toEqual([
      "Model types is empty: give it a brief, a claim or a query",
      "Section 2 has no heading",
    ]);
  });

  it("asks for a style source once the style is on, and for nothing on a digest", () => {
    const on = form({ styleOn: true });
    expect(blockers(on, SURVEY, 4)).toEqual(["Learning the style needs papers: choose a collection or a paper"]);
    const many = Array.from({ length: 65 }, (_, at) => ({ kind: "paper" as const, citekey: `sample_many_${at}` }));
    expect(blockers({ ...on, stylePicks: many }, SURVEY, 4)).toEqual(["At most 64 choices can be measured together: remove 1."]);
    expect(blockers({ ...on, styleMode: "draft" }, SURVEY, 4)).toEqual(["Learning the style needs a draft: pick one"]);
    expect(blockers({ ...on, styleMode: "draft", styleDraft: "d.md" }, SURVEY, 4)).toEqual([]);
    expect(blockers({ ...on, styleMode: "draft" }, DIGEST, 4)).toEqual([]);
  });

  it("names a picked card that can no longer be used, in Advanced alone", () => {
    const why = "Reader card cannot be used: choose another, or No card";
    const picked = form({ card: "mine" });
    expect(blockers(picked, SURVEY, 2, true)).toEqual([why]);
    expect(blockers(picked, SURVEY, 2)).toEqual([]);
    expect(blockers(form(), SURVEY, 2, true)).toEqual([]);
    expect(allBlockers({ ...picked, advanced: true }, SURVEY, true)).toEqual([why]);
    expect(allBlockers(picked, SURVEY, true)).toEqual([]);
  });

  it("names a malformed language tag on the scope step, and only while it is the choice", () => {
    const typed = (otherLanguage: string, language = OTHER) => blockers(form({ language, otherLanguage }), SURVEY, 2);
    expect(typed("British English")).toEqual(["Language is not a language tag: use a form like en-GB"]);
    for (const fine of ["en-GB", "de-DE", " "]) expect(typed(fine)).toEqual([]);
    expect(typed("British English", "en-GB")).toEqual([]);
  });

  it("names a scope text that would break scope.md", () => {
    expect(blockers(form({ reader: "ok\n## Extra" }), SURVEY, 2)).toEqual(['"Who is the reader?" cannot hold a heading line or an HTML comment']);
    expect(blockers(form({ covers: "a <!-- b" }), SURVEY, 2)).toEqual(["Covers cannot hold a heading line or an HTML comment"]);
    expect(blockers(form({ doesNotCover: "x\n  # h" }), SURVEY, 2)).toEqual(["Does not cover cannot hold a heading line or an HTML comment"]);
    expect(blockers(form({ reader: "C# and #1", covers: "a --> b" }), SURVEY, 2)).toEqual(["Covers cannot hold a heading line or an HTML comment"]);
  });

  it("names an objection with no text on the argument step", () => {
    expect(blockers(form({ objections: "fine | S\n| Only a section\nplain\n |" }), SURVEY, 3)).toEqual(["Objection 2 has no text", "Objection 4 has no text"]);
    expect(blockers(form({ objections: "" }), SURVEY, 3)).toEqual([]);
  });

  it("sends a line without a bar as an objection with no section", () => {
    expect(requestBody(form({ advanced: true, objections: "plain" }), SURVEY).scope).toEqual({ objections: [["plain", ""]] });
  });

  it.each(["ok\n## Extra", "a <!-- b"])("holds Simple too for a reader that would break scope.md, and for nothing else of Advanced: %s", (reader) => {
    const simple = form({ reader, covers: "# h", language: OTHER, otherLanguage: "x y", objections: "| s" });
    expect(allBlockers(simple, SURVEY)).toEqual(['"Who is the reader?" cannot hold a heading line or an HTML comment']);
    expect(allBlockers({ ...simple, reader: "fine" }, SURVEY)).toEqual([]);
    expect(allBlockers({ ...simple, advanced: true }, SURVEY)).toHaveLength(4);
  });

  it("gathers Simple's and Advanced's reasons for Create", () => {
    expect(allBlockers(blankForm(), SURVEY)).toEqual(blockers(blankForm(), SURVEY, 1));
    const advanced = { ...blankForm(), advanced: true, sections: [{ heading: "A", brief: "", claims: "", queries: "" }] };
    expect(allBlockers(advanced, SURVEY)).toHaveLength(3);
    const scoped = { ...blankForm(), title: "T", file: "f.md", advanced: true, language: OTHER, otherLanguage: "x y", objections: "| s", sections: [blankRow()] };
    expect(allBlockers(scoped, SURVEY)).toHaveLength(2);
  });
});
