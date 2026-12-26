import { describe, expect, it } from "vitest";

import { ownTitle } from "@/workspace/ownTitle";

describe("whether a draft has a title of its own", () => {
  it.each([
    ["content/drafts/a/survey.md", "A Survey", true],
    ["content/drafts/a/survey.md", "survey", false],
    ["content/drafts/a/v1.2-notes.tex", "v1.2-notes", false],
    ["content/drafts/a/survey.md", null, false],
  ])("reads %s titled %j as %s", (draft, title, own) => {
    expect(ownTitle(draft, title)).toBe(own);
  });
});
