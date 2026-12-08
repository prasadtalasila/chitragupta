import { describe, expect, it } from "vitest";

import { queryOf, withQuery } from "@/outline/outlineQueries";

describe("a query added to outline.md", () => {
  it("joins the section's queries after its last bullet, before what follows", () => {
    const text = "# T\n\n## A\n\nbrief: b\n\nqueries:\n- one\n- two\n\npicks:\n- `k`, p. 1: s\n\n## B\n";
    expect(withQuery(text, "A", "three")).toBe("# T\n\n## A\n\nbrief: b\n\nqueries:\n- one\n- two\n- three\n\npicks:\n- `k`, p. 1: s\n\n## B\n");
  });

  it("goes under an empty queries: label, which may be written in capitals", () => {
    expect(withQuery("## A\nQueries:  \nclaim: c\n", "A", "q")).toBe("## A\nQueries:  \n- q\nclaim: c\n");
  });

  it("starts a queries: block below the section's last line, keeping the blank lines before the next heading", () => {
    expect(withQuery("## A\n\nbrief: b\n\n\n### B\nbrief: c\n", "A", "q")).toBe("## A\n\nbrief: b\n\nqueries:\n- q\n\n\n### B\nbrief: c\n");
    expect(withQuery("## A", "A", "q")).toBe("## A\n\nqueries:\n- q");
  });

  it("keeps the file's CRLF line endings", () => {
    expect(withQuery("## A\r\nbrief: b\r\n", "A", "q")).toBe("## A\r\nbrief: b\r\n\r\nqueries:\r\n- q\r\n");
  });

  it("reads no heading or label inside a comment, and takes the last of two equal headings, as the parser does", () => {
    const text = "## A\nbrief: b\n<!--\n## A\nqueries:\n-->\n<!-- ## A -->\n## A\nbrief: c\n<!-- queries: -->\n";
    expect(withQuery(text, "A", "q")).toBe("## A\nbrief: b\n<!--\n## A\nqueries:\n-->\n<!-- ## A -->\n## A\nbrief: c\n<!-- queries: -->\n\nqueries:\n- q\n");
  });

  it("is null for a heading the file does not have, a `#` title included", () => {
    expect(withQuery("# A\n## B\n", "A", "q")).toBeNull();
  });

  it("is the typed words with their spaces collapsed", () => {
    expect(queryOf("  asset \t models  ")).toBe("asset models");
  });
});
