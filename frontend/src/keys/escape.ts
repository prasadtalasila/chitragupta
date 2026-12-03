export type EscapeStep = "dialog" | "popup" | "clear" | "leave-search" | "leave" | "none";

export interface EscapeState {
  dialog: boolean;
  popup?: boolean;
  inSearch: boolean;
  inTextBox: boolean;
  searching: boolean;
}

// Tried in order, so Esc to leave the prompt box never clears a search, and a second Esc does.
export function escapeStep(state: EscapeState): EscapeStep {
  if (state.dialog) return "dialog";
  if (state.popup) return "popup";
  if (state.inSearch) return state.searching ? "clear" : "leave-search";
  if (state.inTextBox) return "leave";
  return state.searching ? "clear" : "none";
}
