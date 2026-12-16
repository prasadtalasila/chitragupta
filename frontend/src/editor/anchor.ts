import type { Anchor, CardRow, CardType } from "@/cards/types";

import type { Editor } from "./codemirror";

// A type that tracks its sentences is placed where its sentence now is; any other by the mark its row put there.
export function editAnchor(editor: Pick<Editor, "place" | "placeTracked">, row: CardRow, type: CardType): Anchor {
  const { from, top } = type.tracked ? editor.placeTracked(type.name, row.id) : editor.place(row.id);
  return { top, at: from };
}
