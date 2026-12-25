import { codeFolding, foldCode, foldedRanges, foldEffect, foldGutter, foldService, foldState, unfoldCode, unfoldEffect } from "@codemirror/language";
import { type EditorState, type Extension, type Range, StateEffect, StateField } from "@codemirror/state";
import { Decoration, EditorView, keymap, WidgetType } from "@codemirror/view";

import { type LabelledList, type LedgerKeys, missing, NOT_IN_LEDGER, outlineFolds } from "@/outline/folds";
import { plural } from "@/paper/labels";

const listsField = StateField.define<LabelledList[]>({
  create: (state) => outlineFolds(state.doc.toString()).lists,
  update: (lists, transaction) => (transaction.docChanged ? outlineFolds(transaction.newDoc.toString()).lists : lists),
});

const setKeys = StateEffect.define<LedgerKeys>();
const keysField = StateField.define<LedgerKeys>({
  create: () => null,
  update: (keys, transaction) => transaction.effects.findLast((effect) => effect.is(setKeys))?.value ?? keys,
});

// From the end of the label's line, so the label stays in view.
function rangeOf(state: EditorState, list: LabelledList): { from: number; to: number } {
  return { from: state.doc.line(list.line).to, to: state.doc.line(list.last).to };
}

function foldedAt(state: EditorState, from: number): { from: number; to: number } | null {
  let found: { from: number; to: number } | null = null;
  foldedRanges(state).between(from, from, (start, to) => {
    if (start === from) found = { from: start, to };
  });
  return found;
}

class Count extends WidgetType {
  constructor(
    readonly picks: number,
    readonly absent: number,
    readonly folded: boolean,
  ) {
    super();
  }
  override eq(other: Count): boolean {
    return other.picks === this.picks && other.absent === this.absent && other.folded === this.folded;
  }
  override toDOM(view: EditorView): HTMLElement {
    const pill = document.createElement("span");
    pill.className = "cm-picks-count";
    pill.title = this.folded ? "Show the picks" : "Hide the picks";
    pill.textContent = plural(this.picks, "pick");
    if (this.absent) {
      const warning = pill.appendChild(document.createElement("strong"));
      warning.textContent = ` · ${this.absent} not parsed in your corpus`;
    }
    pill.addEventListener("mousedown", (event) => {
      event.preventDefault();
      toggle(view, view.state.doc.lineAt(view.posAtDOM(pill)).number);
    });
    return pill;
  }
}

class Absent extends WidgetType {
  override eq(): boolean {
    return true;
  }
  override toDOM(): HTMLElement {
    const label = document.createElement("span");
    label.className = "cm-not-in-ledger";
    label.textContent = NOT_IN_LEDGER;
    return label;
  }
}

function toggle(view: EditorView, line: number): void {
  const range = rangeOf(view.state, view.state.field(listsField).find((list) => list.line === line)!);
  const folded = foldedAt(view.state, range.from);
  view.dispatch({ effects: folded ? unfoldEffect.of(folded) : foldEffect.of(range) });
}

const labels = EditorView.decorations.compute([listsField, keysField, foldState], (state) => {
  const keys = state.field(keysField);
  const found: Range<Decoration>[] = [];
  for (const list of state.field(listsField).filter(({ picks }) => picks.length)) {
    const { from } = rangeOf(state, list);
    const absent = missing(list.picks.map(({ citekey }) => citekey), keys);
    found.push(Decoration.widget({ widget: new Count(list.picks.length, absent, foldedAt(state, from) !== null), side: -1 }).range(from));
    for (const { line, citekey } of list.picks) {
      if (missing([citekey], keys)) found.push(Decoration.widget({ widget: new Absent(), side: 1 }).range(state.doc.line(line).from + "- ``".length + citekey.length));
    }
  }
  return Decoration.set(found, true);
});

const listFolds = foldService.of((state, start) => {
  const line = state.doc.lineAt(start).number;
  const list = state.field(listsField).find((found) => found.line === line);
  return list ? rangeOf(state, list) : null;
});

const looks = EditorView.baseTheme({
  ".cm-picks-count": { marginInlineStart: "1ch", border: "1px solid var(--border)", borderRadius: "6px", padding: "0 6px", background: "var(--background)", color: "var(--foreground)", cursor: "pointer", fontSize: "0.9em" },
  ".cm-picks-count strong, .cm-not-in-ledger": { color: "var(--destructive)", fontWeight: "600" },
  ".cm-not-in-ledger": { margin: "0 0.5ch", border: "1px solid currentColor", borderRadius: "5px", padding: "0 5px", fontSize: "0.85em", userSelect: "none" },
});

export const outlineFolding: Extension = [
  listsField,
  keysField,
  listFolds,
  codeFolding({
    // A pick list's count is its own label; every other fold keeps CodeMirror's "…".
    preparePlaceholder: (state, { from }) => state.field(listsField).some((list) => list.picks.length > 0 && rangeOf(state, list).from === from),
    placeholderDOM: (_view, onclick, counted) => {
      const mark = document.createElement("span");
      if (counted) return mark;
      mark.className = "cm-foldPlaceholder";
      mark.textContent = "…";
      mark.title = "Unfold";
      mark.addEventListener("click", onclick);
      return mark;
    },
  }),
  foldGutter({ openText: "▾", closedText: "▸" }),
  // Never the fold-all pair, Ctrl-Alt-[ and ]: AltGr sends it where a keyboard types its brackets that way.
  keymap.of([
    { key: "Ctrl-Shift-[", mac: "Cmd-Alt-[", run: foldCode },
    { key: "Ctrl-Shift-]", mac: "Cmd-Alt-]", run: unfoldCode },
  ]),
  labels,
  looks,
];

export function foldPicks(view: EditorView): void {
  const lists = view.state.field(listsField).filter(({ picks }) => picks.length);
  view.dispatch({ effects: lists.map((list) => foldEffect.of(rangeOf(view.state, list))) });
}

export function markLedger(view: EditorView, keys: LedgerKeys): void {
  view.dispatch({ effects: setKeys.of(keys) });
}
