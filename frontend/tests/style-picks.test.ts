import { describe, expect, it } from "vitest";

import type { CollectionEntry } from "@/api/generated/corpus/ledger";
import { pickOf, picksOf, specsOf } from "@/style/picks";

import { OVERVIEW, SYNC } from "./corpus-data";

const entry = (slug: string, display: string): CollectionEntry => ({ slug, display, papers: 1, parsed: 1 });
const all = (entries: CollectionEntry[]) => specsOf(entries.map((each) => pickOf(each, entries)));

describe("what is sent for each choice", () => {
  it("is a collection's own name, and a paper's citekey", () => {
    const twins = entry("twins", "Digital Twins");
    expect(specsOf([pickOf(twins, [twins]), { kind: "paper", citekey: SYNC }])).toEqual(['collection "Digital Twins"', SYNC]);
  });

  it("is the slug where the name would find another collection, or none", () => {
    expect(all([entry("a", "Twins"), entry("b", "twins"), entry("c", "X / Y"), entry("c-1", "x/y")])).toEqual(['collection "a"', 'collection "b"', 'collection "c"', 'collection "c-1"']);
    expect(all([entry("medical-1", "medical"), entry("medical", "Medicine")])).toEqual(['collection "medical-1"', 'collection "Medicine"']);
    expect(all([entry("q", 'A "quoted" one'), entry("n", "two\nlines")])).toEqual(['collection "q"', 'collection "n"']);
  });
});

describe("the picks of a style's present choice", () => {
  it("are its collections, then its single papers where they are known", () => {
    const twins = { name: "Digital Twins", slug: "twins" };
    expect(picksOf({ collections: [twins], papers: [OVERVIEW] })).toEqual([{ kind: "collection", ...twins, spec: 'collection "Digital Twins"' }, { kind: "paper", citekey: OVERVIEW }]);
    expect(picksOf({ collections: [twins], papers: null })).toEqual([{ kind: "collection", ...twins, spec: 'collection "Digital Twins"' }]);
    expect(picksOf(null)).toEqual([]);
  });
});
