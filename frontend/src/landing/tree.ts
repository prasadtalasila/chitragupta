import type { DossierEntry } from "@/api/generated/draft/dossier/list";
import type { BookEntry } from "@/api/generated/draft/spec/status";

import { GENRES, genreLabel } from "./genres";

export interface TreeNode {
  key: string;
  kind: "genre" | "folder" | "draft" | "book";
  label: string;
  count?: number;
  children?: TreeNode[];
  draft?: string;
  file?: string;
  modified?: string | null;
  book?: string;
  state?: string;
  entry?: DossierEntry;
}

const NO_GENRE = "\u0000none";
const KNOWN = GENRES.map((genre) => genre.id);

function byLabel(a: TreeNode, b: TreeNode): number {
  return a.label.localeCompare(b.label);
}

function newestFirst(a: TreeNode, b: TreeNode): number {
  return (b.modified ?? "").localeCompare(a.modified ?? "");
}

function draftNode(entry: DossierEntry & { draft: string }): TreeNode {
  const file = entry.draft.split("/").pop()!;
  return { key: `draft:${entry.draft}`, kind: "draft", label: entry.title ?? file, draft: entry.draft, file, modified: entry.modified, entry };
}

function genreNode(genre: string, entries: readonly (DossierEntry & { draft: string })[]): TreeNode {
  const folders = new Map<string, TreeNode[]>();
  const loose: TreeNode[] = [];
  for (const entry of entries) {
    const shelf = entry.folders.join(" ▸ ");
    if (!shelf) loose.push(draftNode(entry));
    else folders.set(shelf, [...(folders.get(shelf) ?? []), draftNode(entry)]);
  }
  const shelves = [...folders].map(([label, drafts]): TreeNode => ({ key: `folder:${genre}/${label}`, kind: "folder", label, children: drafts.sort(newestFirst) }));
  const label = genre === NO_GENRE ? "No genre recorded" : genreLabel(genre);
  return { key: `genre:${genre}`, kind: "genre", label, count: entries.length, children: [...shelves.sort(byLabel), ...loose.sort(newestFirst)] };
}

function genreOrder(a: string, b: string): number {
  const rank = (genre: string) => (genre === NO_GENRE ? Infinity : KNOWN.includes(genre) ? KNOWN.indexOf(genre) : KNOWN.length);
  return rank(a) - rank(b) || a.localeCompare(b);
}

function bookGroup(books: readonly BookEntry[]): TreeNode[] {
  if (!books.length) return [];
  const children = books.map((book): TreeNode => ({ key: `book:${book.book}`, kind: "book", label: book.title ?? book.book, book: book.book, state: book.state }));
  return [{ key: "genre:\u0000book", kind: "genre", label: "Book", count: books.length, children: children.sort(byLabel) }];
}

// Genre ▸ folder ▸ draft from the core's own fields: the browser derives no folder and no title from a path.
export function buildTree(entries: readonly DossierEntry[], books: readonly BookEntry[] = []): TreeNode[] {
  const groups = new Map<string, (DossierEntry & { draft: string })[]>();
  for (const entry of entries) {
    const genre = entry.genre ?? NO_GENRE;
    groups.set(genre, [...(groups.get(genre) ?? []), entry as DossierEntry & { draft: string }]);
  }
  const genres = [...groups.keys()].sort(genreOrder);
  const nodes = genres.map((genre) => genreNode(genre, groups.get(genre)!));
  const none = genres.at(-1) === NO_GENRE ? nodes.splice(-1) : [];
  return [...nodes, ...bookGroup(books), ...none];
}

function groups(nodes: readonly TreeNode[]): TreeNode[] {
  return nodes.filter((node) => node.children).flatMap((node) => [node, ...groups(node.children!)]);
}

function drafts(node: TreeNode): TreeNode[] {
  return node.children ? node.children.flatMap(drafts) : node.kind === "draft" ? [node] : [];
}

// The genres and folders that hold any of these drafts.
export function holding(tree: readonly TreeNode[], paths: readonly string[]): string[] {
  return groups(tree).filter((node) => drafts(node).some((found) => paths.includes(found.draft!))).map((node) => node.key);
}

// Below 900px only the genre holding the most recently modified draft starts open; folders always do.
// A genre the address names opens alone, at every width.
export function initialExpanded(tree: readonly TreeNode[], narrow: boolean, genre?: string): string[] {
  const named = tree.find((node) => node.key === `genre:${genre}`);
  const folders = groups(tree).filter((node) => node.kind === "folder").map((node) => node.key);
  if (named) return [named.key, ...folders];
  const open = groups(tree).filter((node) => !narrow || node.kind === "folder");
  const newest = tree.flatMap(drafts).sort(newestFirst)[0];
  const home = tree.find((genre) => narrow && newest && drafts(genre).includes(newest));
  return [...(home ? [home.key] : []), ...open.map((node) => node.key)];
}
