import { defaultHighlightStyle, StreamLanguage, syntaxHighlighting } from "@codemirror/language";
import { stex } from "@codemirror/legacy-modes/mode/stex";
import { Compartment, EditorState, type Range, Text } from "@codemirror/state";
import { Decoration, type DecorationSet, EditorView, WidgetType } from "@codemirror/view";

import { scrollViewTo, topLineOf } from "@/editor/codemirror";
import { topOf } from "@/editor/tracked";

import { mathml } from "./math";
import { chip, type ReadContext } from "./render";

const HEADING = /^\s*\\(?:part|chapter|section|subsection|subsubsection)\*?[[{]/;
// What pandoc's LaTeX reader takes as math. An odd run of backslashes escapes the delimiter: `\\[2pt]` is a line break.
const MATH =
  /(?<!(?<!\\)(?:\\\\)*\\)(?:\\begin\{(equation\*?)\}([\s\S]*?)\\end\{\1\}|\\\[([\s\S]*?)\\\]|\$\$([\s\S]+?)\$\$|(?<!\$)\$([^$\n]+?)\$|\\\(([\s\S]*?)\\\))/g;
const CITE = /\\cite[pt]?\*?(?:\[[^\]]*\]){0,2}\{([^}]*)\}/g;

function keysOf(cite: RegExpMatchArray): string[] {
  return cite[1]!.split(",").map((key) => key.trim()).filter(Boolean);
}

export function citedLines(text: string, key: string): number[] {
  const lines = new Set<number>();
  for (const cite of text.matchAll(CITE)) if (keysOf(cite).includes(key)) lines.add(text.slice(0, cite.index).split("\n").length);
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

function matches(text: string, context: ReadContext): Range<Decoration>[] {
  const found: Range<Decoration>[] = [];
  for (const math of text.matchAll(MATH)) {
    const [, , environment, bracket, display, dollar, paren] = math;
    const inline = dollar ?? paren;
    const tex = environment ?? bracket ?? display ?? inline!;
    found.push(widget(math.index, math.index + math[0].length, mathml(tex.trim(), inline === undefined), inline === undefined));
  }
  for (const cite of text.matchAll(CITE)) {
    found.push(widget(cite.index, cite.index + cite[0].length, keysOf(cite).map((key) => chip(key, context)).join("; "), false));
  }
  found.sort((a, b) => a.from - b.from);
  return found.filter((range, index) => index === 0 || range.from >= found[index - 1]!.to);
}

function decorationsOf(doc: Text, context: ReadContext): DecorationSet {
  const lines: Range<Decoration>[] = [];
  for (let number = 1; number <= doc.lines; number += 1) {
    const line = doc.line(number);
    if (HEADING.test(line.text)) lines.push(Decoration.line({ class: "draft-tex-heading" }).range(line.from));
  }
  return Decoration.set([...lines, ...matches(doc.toString(), context)], true);
}

// Given directly, not by a function: a replacement that spans lines may come only from a set.
function drawn(doc: Text, context: ReadContext) {
  return EditorView.decorations.of(decorationsOf(doc, context));
}

export interface TexView {
  setContext(context: ReadContext): void;
  lineAt(x: number, y: number): number | null;
  topLine(): number;
  scrollToLine(line: number): void;
  // The line's top in the scrolled content; the view shows the source, so its lines are the file's.
  topAt(line: number): number;
  readonly scroller: HTMLElement;
  destroy(): void;
}

// Read-only: the source as stored, highlighted, its math and citations drawn in place. Its runtime styles carry the
// page load's nonce, as the editor's do.
export function createTexView(parent: HTMLElement, doc: string, context: ReadContext, nonce: string | undefined): TexView {
  const decorations = new Compartment();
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
        decorations.of(drawn(Text.of(doc.split(/\r?\n/)), context)),
        ...(nonce ? [EditorView.cspNonce.of(nonce)] : []),
      ],
    }),
  });
  return {
    setContext: (next) => view.dispatch({ effects: decorations.reconfigure(drawn(view.state.doc, next)) }),
    lineAt(x, y) {
      const at = view.posAtCoords({ x, y });
      return at === null ? null : view.state.doc.lineAt(at).number;
    },
    topLine: () => topLineOf(view),
    scrollToLine: (line) => scrollViewTo(view, line),
    topAt: (line) => topOf(view, view.state.doc.line(Math.min(Math.max(line, 1), view.state.doc.lines)).from),
    scroller: view.scrollDOM,
    destroy: () => view.destroy(),
  };
}
