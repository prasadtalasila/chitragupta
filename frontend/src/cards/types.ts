import type { Component } from "vue";

export type View = "edit" | "read";

// `worst` is one scale across every type, so rows of different types sort together: the higher, the earlier.
// `group`: rows sharing it sit on one card titled `title`, never merged with nearby rows; `quiet` rows say something
// but are not counted. `settled`: the author has dealt with it for now, and it is one muted line that says so, not
// counted, until it is pressed. `answered`: settled by an answer of theirs, which its quick button takes back. `hide`: the core's id for the words it is about, on a row that can be hidden for now.
export interface CardRow {
  id: string;
  line: number;
  worst: number;
  group?: string;
  title?: string;
  quiet?: boolean;
  settled?: string | null;
  answered?: boolean;
  hide?: string;
}

export interface CardFilter<R extends CardRow = CardRow> {
  key: string;
  label: string;
  test(row: R): boolean;
  // It counts the settled rows, which no other filter does.
  settled?: true;
}

// A type's report as its status dot says it: `text` short ("Support 2 d"), `state` the dot's colour.
export interface Status {
  text: string;
  state: "ok" | "stale" | "busy" | "none";
}

// The panel draws every type the same way; `summary`, `quick` and `detail` each take the row as `row`, and `quick`
// emits `open` to open its row in place. The first filter is the type's default; `multi` lets several be on at once.
// `active` shows the panel for it with no rows. `additive`: a multi-select type whose default is one filter among
// equals, not all of them: it stays on as others are added. `none`: the type has no rows by design for this draft,
// which its capsule says. `unused`: nobody has asked for it on this draft, so the panel closed under the text leaves
// its capsule out. `tracked`: its rows follow their sentences through the view's spans, tracked under the
// type's name. While the type is on: `status` is its dot, `report` (or `note`) its line in the Filters menu, and
// `messages` its live messages under the dots, with any dialog its report's Run asks for.
export interface CardType<R extends CardRow = CardRow> {
  name: string;
  tracked?: boolean;
  tone: string;
  views: readonly View[];
  filters: readonly CardFilter<R>[];
  multi?: boolean;
  additive?: boolean;
  rows(): R[];
  active?(): boolean;
  none?(): boolean;
  unused?(): boolean;
  attrs(row: R): Record<string, unknown>;
  status?(): Status | null;
  report?: Component;
  note?: string;
  messages?: Component;
  // `detail` also takes `asked`: the person opened the row, so it may fetch what costs a call.
  asks?: boolean;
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
