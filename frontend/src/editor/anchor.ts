import type { Anchor, CardRow, CardType } from "@/cards/types";

import type { Editor } from "./codemirror";

// A type that tracks its sentences is placed where its sentence now is; Coverage at its row's line; any other by the
// mark its row put there.
export function editAnchor(editor: Pick<Editor, "place" | "placeTracked" | "placeLine">, row: CardRow, type: CardType): Anchor {
  const { from, top } = type.tracked ? editor.placeTracked(type.name, row.id) : type.name === "Coverage" ? editor.placeLine(row.line) : editor.place(row.id);
  return { top, at: from };
}
