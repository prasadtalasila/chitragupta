import { defaultKeymap, history, historyKeymap } from "@codemirror/commands";
import { markdown } from "@codemirror/lang-markdown";
import { StreamLanguage } from "@codemirror/language";
import { stex } from "@codemirror/legacy-modes/mode/stex";
import { lintGutter, setDiagnostics } from "@codemirror/lint";
import { type ChangeDesc, EditorState, RangeSet, StateEffect, StateField } from "@codemirror/state";
import { Decoration, EditorView, gutter, GutterMarker, keymap, lineNumbers } from "@codemirror/view";

import type { LedgerKeys } from "@/outline/folds";

import { type CiteApi, citeEditing } from "./cited";
import type { Choice, Finding, Level, Mode, StyleFinding } from "./findings";
import { heldSelection } from "./heldSelection";
import { foldPicks, markLedger, outlineFolding } from "./outline";
import { baseField, type ClaimSpan, type ParagraphApi, topOf, trackedApi, rangeHistory, trackedField } from "./tracked";

export interface Editor extends CiteApi, ParagraphApi {
  text(): string;
  replace(text: string): void;
  show(findings: readonly Finding[]): void;
  goto(line: number): void;
  mark(findings: readonly StyleFinding[]): void;
  quiet(id: string, quiet: boolean): void;
  // Whether the text the core's edit replaces still reads as it did: the span as `match`, and its lead and trail.
  fits(id: string, match: string, choice: Choice): boolean;
  // A no-op once the edit no longer fits, as the core refuses it.
  applyFix(id: string, match: string, choice: Choice): void;
  select(id: string): void;
  // Where a finding's span starts now, and the top of its line in the scroller's content, scroll aside.
  place(id: string): { from: number; top: number };
  // Where a line starts and its top, as `place` gives them; line 0 is the text's start.
  placeLine(line: number): { from: number; top: number };
  topLine(): number;
  scrollToLine(line: number): void;
  // The lines a non-empty selection touches, the last not counted when the selection stops at its very start.
  selected(): { first: number; last: number } | null;
  // Offsets of a non-empty selection, in the text's UTF-16 units.
  selection(): { from: number; to: number } | null;
  // The cursor goes to the selection's end.
  deselect(): void;
  focus(): void;
  cursorLine(): number;
  // A coloured dot beside the line holding each offset, the first given per line, which `open` answers when clicked.
  dots(dots: readonly { at: number; tone: string }[], open: () => void): void;
  // The text now equals the file on disk, or (`unknown`) may not: what the next `track` places cards against.
  markBase(unknown: boolean): void;
  // Each cited sentence's paragraph, by card type and id: edited since the base, edited before the last save, where
  // its line is, and its claim selected. Tracking one type's rows leaves every other type's as they were.
  track(owner: string, rows: readonly { id: string; line: number; span: ClaimSpan | null }[]): void;
  unsaved(owner: string, id: string): boolean;
  saved(owner: string, id: string): boolean;
  placeTracked(owner: string, id: string): { from: number; top: number };
  // False, and nothing selected, once the cards were replaced and no longer hold it.
  selectClaim(owner: string, id: string): boolean;
  // `text` in place of the span's words while they still read as `match`, wrapped as its paragraph is; false, and
  // nothing changed, once they do not.
  replaceClaim(owner: string, id: string, match: string, text: string): boolean;
  // Whether the span's words are `match` now, however either is wrapped.
  reads(owner: string, id: string, match: string): boolean;
  // The citekeys an outline's picks are checked against; null until they are read.
  ledger(keys: LedgerKeys): void;
  readonly scroller: HTMLElement;
  destroy(): void;
}

interface Span {
  from: number;
  to: number;
  level: Level;
  // Not underlined: dismissed, or fixed and waiting for the save's style run.
  quiet: boolean;
}

const setSpans = StateEffect.define<Map<string, Span>>();
const quietSpan = StateEffect.define<{ id: string; quiet: boolean }>();

function mapped(spans: Map<string, Span>, changes: ChangeDesc): Map<string, Span> {
  const next = new Map<string, Span>();
  for (const [id, span] of spans) {
    const from = changes.mapPos(span.from, 1);
    next.set(id, { ...span, from, to: Math.max(from, changes.mapPos(span.to, -1)) });
  }
  return next;
}

// Every style finding's span, mapped through each later change, so a card and its underline follow the words.
const spansField = StateField.define<Map<string, Span>>({
  create: () => new Map(),
  update(spans, transaction) {
    let next = transaction.docChanged ? mapped(spans, transaction.changes) : spans;
    for (const effect of transaction.effects) {
      if (effect.is(setSpans)) next = effect.value;
      if (effect.is(quietSpan)) next = new Map(next).set(effect.value.id, { ...next.get(effect.value.id)!, quiet: effect.value.quiet });
    }
    return next;
  },
  provide: (field) =>
    EditorView.decorations.from(field, (spans) =>
      Decoration.set(
        [...spans.values()].filter((span) => !span.quiet && span.to > span.from).map((span) => Decoration.mark({ class: `cm-style-${span.level}` }).range(span.from, span.to)),
        true,
      ),
    ),
});

class Dot extends GutterMarker {
  constructor(readonly tone: string) {
    super();
  }
  override toDOM(): Node {
    const dot = document.createElement("span");
    dot.className = "cm-card-dot";
    dot.style.background = this.tone;
    return dot;
  }
}

const setDots = StateEffect.define<RangeSet<GutterMarker>>();
const dotsField = StateField.define<RangeSet<GutterMarker>>({
  create: () => RangeSet.empty,
  update: (dots, transaction) => transaction.effects.find((effect) => effect.is(setDots))?.value ?? dots.map(transaction.changes),
});

function dotted(view: EditorView, at: number): boolean {
  let found = false;
  view.state.field(dotsField).between(at, at, () => void (found = true));
  return found;
}

const underlines = EditorView.baseTheme({
  ".cm-card-dot": { display: "inline-block", width: "8px", height: "8px", borderRadius: "50%", cursor: "pointer" },
  ".cm-style-error, .cm-style-warning, .cm-style-suggestion": { textDecoration: "underline wavy", textUnderlineOffset: "4px" },
  ".cm-style-error": { textDecorationColor: "var(--destructive)" },
  ".cm-style-warning": { textDecorationColor: "var(--rejected-foreground)" },
  ".cm-style-suggestion": { textDecorationColor: "var(--kept-foreground)" },
});

export function topLineOf(view: EditorView): number {
  return view.state.doc.lineAt(view.lineBlockAtHeight(view.scrollDOM.scrollTop).from).number;
}

export function scrollViewTo(view: EditorView, line: number): void {
  const at = view.state.doc.line(Math.min(Math.max(line, 1), view.state.doc.lines));
  view.scrollDOM.scrollTop = view.lineBlockAt(at.from).top;
}

// Loaded only when the editor opens. Its runtime styles carry this page load's nonce, so the CSP admits them and
// nothing else; the content element carries the browser's own spell checker.
export function createEditor(
  parent: HTMLElement,
  doc: string,
  mode: Mode,
  nonce: string | undefined,
  onChange: () => void,
  onLayout: () => void = () => undefined,
  onSelect: () => void = () => undefined,
  outline = false,
): Editor {
  let opener: () => void;
  const cites = citeEditing(mode === "latex");
  const view = new EditorView({
    parent,
    state: EditorState.create({
      doc,
      extensions: [
        dotsField,
        gutter({ class: "cm-card-dots", markers: (view) => view.state.field(dotsField), domEventHandlers: { mousedown: (view, line) => dotted(view, line.from) && (opener(), true) } }),
        lineNumbers(),
        history(),
        keymap.of([...defaultKeymap, ...historyKeymap]),
        mode === "latex" ? StreamLanguage.define(stex) : markdown(),
        EditorView.lineWrapping,
        EditorView.theme({ "&": { height: "100%" } }),
        EditorView.contentAttributes.of({ spellcheck: "true", tabindex: "0", "aria-label": "Draft text" }),
        EditorView.updateListener.of((update) => {
          if (update.docChanged) onChange();
          if (update.docChanged || update.geometryChanged || update.heightChanged) onLayout();
          // An edit elsewhere moves the selection without setting it.
          if (update.selectionSet || update.docChanged) onSelect();
        }),
        lintGutter(),
        spansField,
        baseField,
        trackedField,
        rangeHistory,
        cites.extension,
        heldSelection,
        underlines,
        ...(outline ? [outlineFolding] : []),
        ...(nonce ? [EditorView.cspNonce.of(nonce)] : []),
      ],
    }),
  });
  if (outline) foldPicks(view);
  const lineAt = (line: number) => view.state.doc.line(Math.min(Math.max(line, 1), view.state.doc.lines));
  const spanOf = (id: string) => view.state.field(spansField).get(id);
  const fits = (id: string, match: string, choice: Choice) => {
    const span = spanOf(id)!;
    const slice = (from: number, to: number) => view.state.sliceDoc(Math.max(from, 0), to);
    const around = slice(span.from - choice.lead.length, span.from) === choice.lead && slice(span.to, span.to + choice.trail.length) === choice.trail;
    return !span.quiet && around && slice(span.from, span.to) === match;
  };
  return {
    text: () => view.state.doc.toString(),
    replace(text) {
      view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: text } });
      if (outline) foldPicks(view);
    },
    ledger(keys) {
      if (outline) markLedger(view, keys);
    },
    show(findings) {
      const diagnostics = findings.map((found) => {
        const line = lineAt(found.line);
        return { from: line.from, to: line.to, severity: found.severity, message: found.message, source: found.source };
      });
      view.dispatch(setDiagnostics(view.state, diagnostics));
    },
    mark(findings) {
      const spans = new Map<string, Span>();
      for (const found of findings) {
        const line = found.line < 1 ? { from: 0, to: 0 } : lineAt(found.line);
        spans.set(found.id, { from: found.from ?? line.from, to: found.to ?? line.to, level: found.level, quiet: Boolean(found.dismissed) });
      }
      view.dispatch({ effects: setSpans.of(spans) });
    },
    quiet: (id, quiet) => view.dispatch({ effects: quietSpan.of({ id, quiet }) }),
    fits,
    applyFix(id, match, choice) {
      if (!fits(id, match, choice)) return;
      const span = spanOf(id)!;
      const changes = { from: span.from - choice.lead.length, to: span.to + choice.trail.length, insert: choice.text };
      view.dispatch({ changes, effects: quietSpan.of({ id, quiet: true }) });
    },
    select(id) {
      const span = spanOf(id)!;
      view.dispatch({ selection: { anchor: span.from, head: span.to }, scrollIntoView: true });
      view.focus();
    },
    place(id) {
      const { from } = spanOf(id)!;
      return { from, top: topOf(view, from) };
    },
    placeLine(line) {
      const from = line < 1 ? 0 : lineAt(line).from;
      return { from, top: topOf(view, from) };
    },
    goto(line) {
      const at = lineAt(line).from;
      view.dispatch({ selection: { anchor: at }, scrollIntoView: true });
      view.focus();
    },
    selected() {
      const { from, to, empty } = view.state.selection.main;
      if (empty) return null;
      const first = view.state.doc.lineAt(from).number;
      const end = view.state.doc.lineAt(to);
      return { first, last: to === end.from && end.number > first ? end.number - 1 : end.number };
    },
    selection() {
      const { from, to, empty } = view.state.selection.main;
      return empty ? null : { from, to };
    },
    deselect: () => view.dispatch({ selection: { anchor: view.state.selection.main.to } }),
    focus: () => view.focus(),
    cursorLine: () => view.state.doc.lineAt(view.state.selection.main.head).number,
    dots(dots, open) {
      opener = open;
      const doc = view.state.doc;
      const lines = new Map(dots.map((dot) => [doc.lineAt(dot.at).from, dot.tone] as const).reverse());
      const marks = [...lines].map(([from, tone]) => new Dot(tone).range(from));
      view.dispatch({ effects: setDots.of(RangeSet.of(marks, true)) });
    },
    topLine: () => topLineOf(view),
    scrollToLine: (line) => scrollViewTo(view, line),
    ...trackedApi(view, mode === "latex"),
    ...cites.api(view),
    scroller: view.scrollDOM,
    destroy: () => view.destroy(),
  };
}
