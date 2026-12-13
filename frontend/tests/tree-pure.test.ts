import { describe, expect, it } from "vitest";

import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import type { BookEntry } from "@/api/generated/draft/spec/status";
import { buildTree, initialExpanded, type TreeNode } from "@/landing/tree";

function entry(draft: string, genre: string | null, folders: string[], modified: string, title: string | null = null): DossierEntry {
  const name = draft.replace(/^content\/drafts\//, "").replace(/\.(md|tex)$/, "");
  return { name, draft_missing: false, draft, genre, modified, folders, title: title ?? name, style: null };
}

const ENTRIES: DossierEntry[] = [
  entry("content/drafts/notes-on-fmi.md", null, [], "2026-11-20T00:00:00Z", "notes-on-fmi"),
  entry("content/drafts/dt/cosim/survey.md", "survey", ["dt", "cosim"], "2026-12-01T00:00:00Z", "Co-simulation"),
  entry("content/drafts/dt/survey.md", "survey", ["dt"], "2026-12-02T00:00:00Z", "Digital twins"),
  entry("content/drafts/dt/older.md", "survey", ["dt"], "2026-11-02T00:00:00Z", "Older"),
  entry("content/drafts/loose.md", "survey", [], "2026-10-02T00:00:00Z", "Loose"),
  entry("content/drafts/paper.md", "research-paper", [], "2026-11-01T00:00:00Z", "A paper"),
  entry("content/drafts/zed.md", "zeta-notes", [], "2026-11-01T00:00:00Z", "Zed"),
  entry("content/drafts/dt/tutorial.md", "tutorial", ["dt"], "2026-11-30T00:00:00Z", "Build a twin"),
];

const BOOKS: BookEntry[] = [
  { book: "content/drafts/zz-book", title: null, state: "problems" },
  { book: "content/drafts/dt-book", title: "Digital Twins", state: "signed" },
];

function shape(nodes: readonly TreeNode[]): unknown[] {
  return nodes.map((node) => (node.children ? { [node.label]: shape(node.children) } : node.label));
}

describe("buildTree", () => {
  it("groups by genre in the cards' order, other genres alphabetically, then Book, then no genre", () => {
    expect(buildTree(ENTRIES, BOOKS).map((node) => [node.label, node.count])).toEqual([
      ["Survey", 4],
      ["Tutorial", 1],
      ["research-paper", 1],
      ["zeta-notes", 1],
      ["Book", 2],
      ["No genre recorded", 1],
    ]);
  });

  it("nests folders alphabetically before loose drafts, and drafts newest first, by title", () => {
    expect(shape(buildTree(ENTRIES))[0]).toEqual({
      Survey: [{ dt: ["Digital twins", "Older"] }, { "dt ▸ cosim": ["Co-simulation"] }, "Loose"],
    });
  });

  it("puts a folder under every genre that has a draft in it", () => {
    const tree = buildTree(ENTRIES);
    expect(tree[1]!.children!.map((node) => node.label)).toEqual(["dt"]);
    expect(tree[1]!.children![0]!.key).not.toBe(tree[0]!.children![0]!.key);
  });

  it("carries a draft's path, file name and time, and a book's state, sorted by title", () => {
    const tree = buildTree(ENTRIES, BOOKS);
    const draft = tree[0]!.children![0]!.children![0]!;
    expect(draft).toMatchObject({ kind: "draft", draft: "content/drafts/dt/survey.md", file: "survey.md", modified: "2026-12-02T00:00:00Z" });
    const books = tree[4]!.children!;
    expect(books.map((node) => [node.kind, node.label, node.book, node.state])).toEqual([
      ["book", "content/drafts/zz-book", "content/drafts/zz-book", "problems"],
      ["book", "Digital Twins", "content/drafts/dt-book", "signed"],
    ]);
  });

  it("falls back to the file name for a draft the core sent no title for, and omits an empty Book group", () => {
    const tree = buildTree([{ ...ENTRIES[0]!, title: null }], []);
    expect(tree.map((node) => node.label)).toEqual(["No genre recorded"]);
    expect(tree[0]!.children![0]!.label).toBe("notes-on-fmi.md");
  });

  it("orders drafts with no time last", () => {
    const tree = buildTree([{ ...ENTRIES[4]!, modified: null }, ENTRIES[3]!, { ...ENTRIES[2]!, modified: null }].map((found) => ({ ...found, folders: [] })));
    expect(tree[0]!.children!.map((node) => node.label)).toEqual(["Older", "Loose", "Digital twins"]);
  });
});

describe("initialExpanded", () => {
  it("opens every group at 900px and up", () => {
    const tree = buildTree(ENTRIES, BOOKS);
    expect(initialExpanded(tree, false)).toHaveLength(6 + 3);
  });

  it("opens only the newest draft's genre and its folders below 900px", () => {
    const tree = buildTree(ENTRIES, BOOKS);
    const keys = initialExpanded(tree, true);
    expect(keys).toContain(tree[0]!.key);
    expect(keys).not.toContain(tree[1]!.key);
    expect(keys).not.toContain(tree[4]!.key);
    expect(keys).toEqual(expect.arrayContaining(tree[0]!.children!.filter((node) => node.children).map((node) => node.key)));
  });

  it("opens every folder below 900px, whatever genre it sits in", () => {
    const tree = buildTree(ENTRIES, BOOKS);
    expect(initialExpanded(tree, true)).toContain(tree[1]!.children![0]!.key);
  });

  it("opens nothing below 900px when there is no draft", () => {
    expect(initialExpanded(buildTree([], BOOKS), true)).toEqual([]);
  });
});
