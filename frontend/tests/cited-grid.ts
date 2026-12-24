import { EditorView } from "@codemirror/view";
import { vi } from "vitest";

import type { CitedSentence } from "@/api/generated/review/sources";
import { createEditor, type Editor } from "@/editor/codemirror";
import type { Mode } from "@/editor/findings";

import { ANOMALY, FACTORY, INTEROP, OVERVIEW, SYNC } from "./corpus-data";

export const KNOWN = new Set([ANOMALY, FACTORY, INTEROP, OVERVIEW, SYNC]);
const WIDE = 10;
const TALL = 20;

interface Grid {
  view: EditorView;
  wrap: number;
}

let grid: Grid | null = null;

function cellOf({ view, wrap }: Grid, at: number): { row: number; column: number } {
  const line = view.state.doc.lineAt(at);
  let row = 0;
  for (let number = 1; number < line.number; number += 1) row += Math.max(1, Math.ceil(view.state.doc.line(number).length / wrap));
  return { row: row + Math.floor((at - line.from) / wrap), column: (at - line.from) % wrap };
}

Range.prototype.getBoundingClientRect = () => new DOMRect();
Range.prototype.getClientRects = function (this: Range) {
  const rects = new Map<number, DOMRect>();
  if (grid?.view.contentDOM.contains(this.startContainer)) {
    const [from, to] = [grid.view.posAtDOM(this.startContainer, this.startOffset), grid.view.posAtDOM(this.endContainer, this.endOffset)];
    for (let at = from; at < to; at += 1) {
      const { row, column } = cellOf(grid, at);
      const rect = rects.get(row) ?? new DOMRect(column * WIDE, row * TALL, 0, TALL);
      rects.set(row, new DOMRect(rect.x, rect.y, rect.width + WIDE, TALL));
    }
  }
  return [...rects.values()] as unknown as DOMRectList;
};

function nearest({ view, wrap }: Grid, { x, y }: { x: number; y: number }): number {
  let row = Math.floor(y / TALL);
  for (let number = 1; number <= view.state.doc.lines; number += 1) {
    const line = view.state.doc.line(number);
    const rows = Math.max(1, Math.ceil(line.length / wrap));
    if (row < rows) return Math.min(line.from + row * wrap + Math.min(wrap, Math.round(x / WIDE)), line.to);
    row -= rows;
  }
  return view.state.doc.length;
}

export interface Gridded {
  view: EditorView;
  // The middle of the first character of `text`, or of the one `into` it, in the editor now.
  on(text: string, into?: number): [number, number];
  insert(at: number, text: string): void;
  remove(from: number, to: number): void;
  replace(from: string, to: string): void;
}

export interface Drawn extends Gridded {
  made: Editor;
}

export function drawn(text: string, mode: Mode = "markdown", wrap = 1000): Drawn {
  const parent = document.body.appendChild(document.createElement("div"));
  const made = createEditor(parent, text, mode, undefined, () => undefined);
  return { made, ...gridded(EditorView.findFromDOM(parent.querySelector(".cm-editor") as HTMLElement)!, wrap) };
}

// Lays an editor's text out in cells of one size.
export function gridded(view: EditorView, wrap = 1000): Gridded {
  const written = () => view.state.doc.toString();
  const on: Grid = { view, wrap };
  grid = on;
  vi.spyOn(view, "posAtCoords").mockImplementation(((coords: { x: number; y: number }) => (coords.y < 0 ? null : nearest(on, coords))) as never);
  const change = (from: number, to: number, insert: string) => view.dispatch({ changes: { from, to, insert } });
  return {
    view,
    on(found, into = 0) {
      const { row, column } = cellOf(on, written().indexOf(found) + into);
      return [column * WIDE + WIDE / 2, row * TALL + TALL / 2];
    },
    insert: (at, added) => change(at, at, added),
    remove: (from, to) => change(from, to, ""),
    replace(from, to) {
      const at = written().indexOf(from);
      change(at, at + from.length, to);
    },
  };
}

// The core's answer for each `written` citation in turn, the next one found after the last.
export function cited(text: string, ...each: [written: string, citekey: string, card: string][]): CitedSentence[] {
  let from = 0;
  return each.map(([written, citekey, card]) => {
    const at = text.indexOf(written, from);
    from = at + written.length;
    const before = text.slice(0, at).split("\n");
    const line = before.length;
    const from_col = [...before.at(-1)!].length;
    const place = { line, from_col, to_col: from_col + [...written].length };
    return { span: { from_line: line, from_col: 0, to_line: line, to_col: 1 }, citekeys: [{ citekey, card, places: [place] }] };
  });
}

let moved = 0;
document.dispatchEvent(new MouseEvent("pointermove", { screenX: -1 }));

export function mouse(view: EditorView, type: string, [clientX, clientY]: [number, number], more: MouseEventInit = {}): MouseEvent {
  const init = { bubbles: type !== "mouseleave", cancelable: true, clientX, clientY, screenX: ++moved, ...more };
  if (type === "mousemove") view.contentDOM.dispatchEvent(new MouseEvent("pointermove", init));
  const event = new MouseEvent(type, init);
  view.contentDOM.dispatchEvent(event);
  return event;
}
