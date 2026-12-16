import type { Component } from "vue";

export type View = "edit" | "read";

// `worst` is one scale across every type, so rows of different types sort together: the higher, the earlier.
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
// emits `open` to open its row in place. The first filter is the type's default; `multi` lets several be on at once.
// `header`, when given, sits under the chips while the type is on; `active` shows the panel for it with no rows.
// `tracked`: its rows follow their sentences through the view's spans, tracked under the type's name.
export interface CardType<R extends CardRow = CardRow> {
  name: string;
  tracked?: boolean;
  tone: string;
  views: readonly View[];
  filters: readonly CardFilter<R>[];
  multi?: boolean;
  rows(): R[];
  active?(): boolean;
  attrs(row: R): Record<string, unknown>;
  header?: Component;
  summary: Component;
  quick: Component;
  detail: Component;
}

// Where a row's words are: `top` in the text's scrolled content, `at` its offset in the text.
export interface Anchor {
  top: number;
  at: number;
}

// A card Read view's Rephrase asked Edit view to select: its type's name and its row's id.
export interface Claim {
  type: string;
  id: string;
}
