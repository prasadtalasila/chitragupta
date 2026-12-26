import { defaultHighlightStyle, StreamLanguage, syntaxHighlighting } from "@codemirror/language";
import { stex } from "@codemirror/legacy-modes/mode/stex";
import { Compartment, EditorState, type Range, Text } from "@codemirror/state";
import { Decoration, type DecorationSet, EditorView, WidgetType } from "@codemirror/view";

import { scrollViewTo, topLineOf } from "@/editor/codemirror";
import { topOf } from "@/editor/tracked";

import { type Pointed, placeOf } from "./cited";
import { mathml } from "./math";
import { chip, type ReadContext } from "./render";
import { keysIn, type TexCite, texCites } from "./texCites";

const HEADING = /^\s*\\(?:part|chapter|section|subsection|subsubsection)\*?[[{]/;
// What pandoc's LaTeX reader takes as math. An odd run of backslashes escapes the delimiter: `\\[2pt]` is a line break.
const MATH =
  /(?<!(?<!\\)(?:\\\\)*\\)(?:\\begin\{(equation\*?)\}([\s\S]*?)\\end\{\1\}|\\\[([\s\S]*?)\\\]|\$\$([\s\S]+?)\$\$|(?<!\$)\$([^$\n]+?)\$|\\\(([\s\S]*?)\\\))/g;
const CITE = /\\cite[pt]?\*?(?:\[[^\]]*\]){0,2}\{([^}]*)\}/g;

const CHOSEN = Decoration.line({ attributes: { "data-chosen": "" } });

export function citedLines(text: string, key: string): number[] {
  const lines = new Set<number>();
  for (const cite of text.matchAll(CITE)) if (keysIn(cite[1]!).some((found) => found.key === key)) lines.add(text.slice(0, cite.index).split("\n").length);
  return [...lines];
}

class HtmlWidget extends WidgetType {
  constructor(
    readonly html: string,
    readonly block: boolean,
  ) {
    super();
  }

  override eq(other: HtmlWidget): boolean {
    return other.html === this.html;
  }

  toDOM(): HTMLElement {
    const element = document.createElement(this.block ? "div" : "span");
    element.className = this.block ? "draft-math" : "draft-tex-inline";
    element.innerHTML = this.html;
    return element;
  }
}

function widget(from: number, to: number, html: string, block: boolean): Range<Decoration> {
  return Decoration.replace({ widget: new HtmlWidget(html, block) }).range(from, to);
}

function matches(text: string, context: ReadContext, cites: readonly TexCite[]): Range<Decoration>[] {
  const found: Range<Decoration>[] = [];
  for (const math of text.matchAll(MATH)) {
    const [, , environment, bracket, display, dollar, paren] = math;
    const inline = dollar ?? paren;
    const tex = environment ?? bracket ?? display ?? inline!;
    found.push(widget(math.index, math.index + math[0].length, mathml(tex.trim(), inline === undefined), inline === undefined));
  }
  // A key in a comment or a listing is not among them, and its chip has no place.
  const places = new Map(cites.map((cite) => [cite.from, cite.at]));
  for (const cite of text.matchAll(CITE)) {
    const to = cite.index + cite[0].length;
    const braced = to - 1 - cite[1]!.length;
    found.push(widget(cite.index, to, keysIn(cite[1]!).map(({ key, from }) => chip(key, context, places.get(braced + from))).join("; "), false));
  }
  found.sort((a, b) => a.from - b.from);
  return found.filter((range, index) => index === 0 || range.from >= found[index - 1]!.to);
}

function decorationsOf(doc: Text, context: ReadContext, cites: readonly TexCite[]): DecorationSet {
  const lines: Range<Decoration>[] = [];
  for (let number = 1; number <= doc.lines; number += 1) {
    const line = doc.line(number);
    if (HEADING.test(line.text)) lines.push(Decoration.line({ class: "draft-tex-heading" }).range(line.from));
  }
  return Decoration.set([...lines, ...matches(doc.toString(), context, cites)], true);
}

// Given directly, not by a function: a replacement that spans lines may come only from a set.
function drawn(doc: Text, context: ReadContext, cites: readonly TexCite[]) {
  return EditorView.decorations.of(decorationsOf(doc, context, cites));
}

export interface TexView {
  setContext(context: ReadContext): void;
  // The line a drawn `.cm-line` starts at; a formula over several lines is drawn as one.
  lineOf(drawn: HTMLElement): number;
  // Marks the line with `data-chosen`.
  choose(line: number | null): void;
  // The cited key whose own characters are there, as text: a command drawn as chips has none.
  keyAt(x: number, y: number): Pointed | null;
  topLine(): number;
  scrollToLine(line: number): void;
  // The line's top in the scrolled content; the view shows the source, so its lines are the file's.
  topAt(line: number): number;
  readonly scroller: HTMLElement;
  destroy(): void;
}

function keyUnder(view: EditorView, cites: readonly TexCite[], x: number, y: number): Pointed | null {
  // The nearest position, which may be past the line's end or in its margin.
  const at = view.posAtCoords({ x, y });
  const cite = cites.find(({ from, to }) => at !== null && from <= at && at <= to);
  if (!cite) return null;
  const boxes = Array.from({ length: cite.to - cite.from }, (_, index) => view.coordsForChar(cite.from + index)).filter((box) => box !== null);
  const under = boxes.find((box) => box.left <= x && x <= box.right && box.top <= y && y <= box.bottom);
  if (!under) return null;
  // A wrapped key is on two rows: the one under the pointer.
  const row = boxes.filter((box) => box.top < under.bottom && under.top < box.bottom);
  const left = Math.min(...row.map((box) => box.left));
  const rect = new DOMRect(left, under.top, Math.max(...row.map((box) => box.right)) - left, under.bottom - under.top);
  return { citekey: cite.citekey, at: placeOf(cite.at), rect };
}

// Read-only: the source as stored, highlighted, its math and citations drawn in place. Its runtime styles carry the
// page load's nonce, as the editor's do.
export function createTexView(parent: HTMLElement, doc: string, context: ReadContext, nonce: string | undefined): TexView {
  const decorations = new Compartment();
  const chosen = new Compartment();
  const text = Text.of(doc.split(/\r?\n/));
  const cites = texCites(text);
  const view = new EditorView({
    parent,
    state: EditorState.create({
      doc,
      extensions: [
        StreamLanguage.define(stex),
        syntaxHighlighting(defaultHighlightStyle),
        EditorState.readOnly.of(true),
        EditorView.editable.of(false),
        EditorView.lineWrapping,
        EditorView.contentAttributes.of({ tabindex: "0", "aria-label": "Draft text, read only", "aria-readonly": "true" }),
        EditorView.theme({ "&": { height: "100%" } }),
        decorations.of(drawn(text, context, cites)),
        chosen.of([]),
        ...(nonce ? [EditorView.cspNonce.of(nonce)] : []),
      ],
    }),
  });
  return {
    setContext: (next) => view.dispatch({ effects: decorations.reconfigure(drawn(view.state.doc, next, cites)) }),
    lineOf: (found) => view.state.doc.lineAt(view.posAtDOM(found)).number,
    choose(line) {
      const mark = line === null ? [] : EditorView.decorations.of(Decoration.set(CHOSEN.range(view.state.doc.line(line).from)));
      view.dispatch({ effects: chosen.reconfigure(mark) });
    },
    keyAt: (x, y) => keyUnder(view, cites, x, y),
    topLine: () => topLineOf(view),
    scrollToLine: (line) => scrollViewTo(view, line),
    topAt: (line) => topOf(view, view.state.doc.line(Math.min(Math.max(line, 1), view.state.doc.lines)).from),
    scroller: view.scrollDOM,
    destroy: () => view.destroy(),
  };
}
