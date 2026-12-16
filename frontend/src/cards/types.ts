import type { Component } from "vue";

export type View = "edit" | "read";

// `worst` is one scale across every type, so rows of different types sort together: the higher, the earlier.
// `group`: rows sharing it sit on one card titled `title`, never merged with nearby rows; `quiet` rows say something
// but are not counted.
export interface CardRow {
  id: string;
  line: number;
  worst: number;
  group?: string;
  title?: string;
  quiet?: boolean;
}

export interface CardFilter<R extends CardRow = CardRow> {
  key: string;
  label: string;
  test(row: R): boolean;
}

// The panel draws every type the same way; `summary`, `quick` and `detail` each take the row as `row`, and `quick`
// emits `open` to open its row in place. The first filter is the type's default; `multi` lets several be on at once.
// `header`, when given, sits under the chips while the type is on; `active` shows the panel for it with no rows.
export interface CardType<R extends CardRow = CardRow> {
  name: string;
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
