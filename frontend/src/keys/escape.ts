export type EscapeStep = "dialog" | "popup" | "clear" | "leave-search" | "leave" | "back" | "none";

export interface EscapeState {
  dialog: boolean;
  popup?: boolean;
  // R1 with focus in the reader, its list or on <body>.
  reader?: boolean;
  inSearch: boolean;
  inTextBox: boolean;
  // Text in the box while focus is there; marked words in the open paper otherwise.
  searching: boolean;
}

// Tried in order, so Esc to leave the prompt box never clears the marks, and a second Esc does.
export function escapeStep(state: EscapeState): EscapeStep {
  if (state.dialog) return "dialog";
  if (state.popup) return "popup";
  if (state.inSearch) return state.searching ? "clear" : "leave-search";
  if (state.inTextBox) return "leave";
  if (state.searching) return "clear";
  return state.reader ? "back" : "none";
}
