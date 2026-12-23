export interface Piece {
  text: string;
  italic: boolean;
}

function plain(text: string): string {
  return text.replace(/\\([*_`[\]])/g, "$1");
}

// A core IEEE entry's Markdown, which is only `*title or venue*` and backslash escapes, as text to draw.
export function piecesOf(entry: string): Piece[] {
  return entry
    .split(/(?<!\\)\*((?:\\.|[^*\\])+)\*/)
    .map((text, at) => ({ text: plain(text), italic: at % 2 === 1 }))
    .filter((piece) => piece.text !== "");
}
