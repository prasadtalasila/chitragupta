import type { Component } from "vue";

export type View = "edit" | "read";

// `worst`: the higher, the earlier the row sits in its group.
export interface CardRow {
  id: string;
  line: number;
  worst: number;
}

export interface CardFilter<R extends CardRow = CardRow> {
  key: string;
  label: string;
  test(row: R): boolean;
}

// The panel draws every type the same way; `summary`, `quick` and `detail` each take the row as `row`, and `quick`
// emits `open` to open its row in place. The first filter is the type's default.
export interface CardType<R extends CardRow = CardRow> {
  name: string;
  tone: string;
  views: readonly View[];
  filters: readonly CardFilter<R>[];
  rows(): R[];
  attrs(row: R): Record<string, unknown>;
  summary: Component;
  quick: Component;
  detail: Component;
}

// Where a row's words are: `top` in the text's scrolled content, `at` its order in the text.
export interface Anchor {
  top: number;
  at: number;
}
