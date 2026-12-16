// The cards' chord, in the pane chords' family: Ctrl even on macOS, and Shift. CARD_SHORTCUT lists it.
export const CHORD = "Ctrl+Shift+7";

export function isCardsKey(event: KeyboardEvent): boolean {
  return event.code === "Digit7" && event.ctrlKey && event.shiftKey && !event.altKey && !event.metaKey;
}
