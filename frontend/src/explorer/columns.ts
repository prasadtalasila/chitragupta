import type { LedgerRow } from "@/api/generated/corpus/ledger";
import { statusWord } from "@/corpus/labels";

import type { Sort } from "./query";

export interface Column {
  sort: Exclude<Sort, "match">;
  label: string;
  cell: (row: LedgerRow) => string;
  // Drawn only from this width of the table on: at it, every column has its least width with nothing to scroll.
  from?: string;
}

export const COLUMNS: readonly Column[] = [
  { sort: "citekey", label: "Citekey", cell: (row) => row.citekey },
  { sort: "title", label: "Title", cell: (row) => row.title ?? row.citekey },
  { sort: "authors", label: "Authors", cell: (row) => row.authors.join(", "), from: "hidden @[32rem]:block" },
  { sort: "year", label: "Year", cell: (row) => (row.year === null ? "" : String(row.year)), from: "hidden @[37rem]:block" },
  { sort: "status", label: "Status", cell: (row) => statusWord(row.status), from: "hidden @[44rem]:block" },
];

export const SORT_NAMES: Readonly<Record<Sort, string>> = {
  match: "match",
  citekey: "citekey",
  title: "title",
  authors: "authors",
  year: "year",
  status: "status",
};

export function ariaSort(column: Column, sort: Sort, desc: boolean): "ascending" | "descending" | "none" {
  if (column.sort !== sort) return "none";
  return desc ? "descending" : "ascending";
}

// A click sorts by the column; a second click on it reverses the order.
export function nextSort(column: Column, sort: Sort, desc: boolean): { sort: Sort; desc: boolean } {
  return column.sort === sort ? { sort, desc: !desc } : { sort: column.sort, desc: false };
}

export function countLine(shown: number, total: number | null, sort: Sort): string {
  const counted = total === null || total === shown ? `${shown}` : `${shown} of ${total}`;
  return `${counted} · sorted by ${SORT_NAMES[sort]}`;
}
