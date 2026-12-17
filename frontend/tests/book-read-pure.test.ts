import { describe, expect, it } from "vitest";

import { firstChoice, freshness, groups, offers, rangeOf } from "@/book/read";

import { builtAssembly, builtChapters } from "./book-built-data";
import { pipeline, tablePipeline } from "./book-data";

describe("the Show menu's groups", () => {
  it("names a part by the id when the outline no longer holds it, and lists the entire book by its file when the PDF was not built", () => {
    const found = groups(builtAssembly({ pdf: null, files: builtAssembly().files.filter((file) => file.kind !== "book_pdf") }), pipeline({ units: null }));
    expect(found.map((group) => group.label)).toEqual(["", "Front matter", "part-what", "part-honest", "Appendices"]);
    expect(found[0]!.choices).toEqual([{ id: "book", label: "Entire book", range: "book.tex" }]);
  });

  it("has no entire book when neither book.pdf nor book.tex exists, and names back matter", () => {
    const chapters = [{ ...builtChapters()[0]!, matter: "back" as const }];
    expect(groups(builtAssembly({ files: [], chapters }), tablePipeline()).map((group) => group.label)).toEqual(["Back matter"]);
  });

  it("picks the named choice, else the first, else nothing", () => {
    const found = groups(builtAssembly(), tablePipeline());
    expect([firstChoice(found, "ch-sync"), firstChoice(found, "nope"), firstChoice(found, null), firstChoice([], "x")]).toEqual(["ch-sync", "book", "book", null]);
  });

  it("says a one-page chapter's range as a page", () => {
    expect(rangeOf({ ...builtChapters()[0]! })).toBe("page 3");
  });
});

describe("a choice's formats", () => {
  it("offers a book whose PDF was not built only LaTeX", () => {
    const assembly = builtAssembly({ files: builtAssembly().files.filter((file) => file.kind !== "book_pdf") });
    expect(offers(assembly, "book").map((offer) => offer.format)).toEqual(["tex"]);
  });
});

describe("whether the built book is current", () => {
  it("is never when there is no status, unfinished when the run did not end, and current when nothing moved", () => {
    const every = ["ch-intro", "ch-vocabulary", "ch-staleness", "ch-sync", "ch-math"];
    const base = tablePipeline(every);
    const assembled = pipeline({ ...base, stops: base.stops.map((stop) => (stop.id === "assemble" ? { ...stop, state: "assembled" as const } : stop)) });
    expect(freshness(null, assembled)).toEqual({ kind: "never" });
    expect(freshness(builtAssembly({ state: "failed" }), assembled)).toEqual({ kind: "unfinished", state: "failed" });
    expect(freshness(builtAssembly(), assembled)).toEqual({ kind: "current" });
    expect(freshness(builtAssembly(), pipeline({ ...assembled, units: null }))).toEqual({ kind: "current" });
  });
});
