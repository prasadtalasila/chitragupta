type DragState = "horizontal" | "vertical" | "intersection";

const CURSORS: Readonly<Record<DragState, string>> = {
  horizontal: "ew-resize",
  vertical: "ns-resize",
  intersection: "move",
};

// Stands in for reka-ui's dist/utils/style.js in its splitter registry (build/reka-cursor.ts):
// a data attribute that base.css styles, where Reka would append a <style> element.
export function setGlobalCursorStyle(state: DragState): void {
  document.documentElement.dataset.resizeCursor = CURSORS[state];
}

export function resetGlobalCursorStyle(): void {
  delete document.documentElement.dataset.resizeCursor;
}
