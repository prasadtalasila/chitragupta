export type Platform = "mac" | "other";

export type Action =
  | "search"
  | "step"
  | "focus-corpus"
  | "focus-paper"
  | "focus-agent"
  | "toggle-side"
  | "toggle-agent"
  | "home"
  | "console"
  | "mode"
  | "help"
  | "shortcuts"
  | "escape"
  | "send"
  | "stop"
  | "recall";

export const GROUPS = ["General", "Panes", "Drafts", "Papers", "Agent", "Resize handles"] as const;

// A row with no action is listed only: a resize handle or the passage list binds its own keys.
export interface Shortcut {
  group: (typeof GROUPS)[number];
  action?: Action;
  keys: string;
  description: string;
  code?: string;
  key?: string;
  // Ctrl everywhere, even on macOS, where Cmd+Shift+3 takes a screenshot.
  ctrl?: boolean;
  // Ctrl, or Cmd on macOS.
  primary?: boolean;
  // "either": Shift chooses the direction, as F3 and Shift+F3 do.
  shift?: boolean | "either";
}

// #1261's table, which the shortcut list shows. The pane shortcuts match by code: Shift+1 is "!" on a US
// layout and other characters elsewhere.
export const SHORTCUTS: readonly Shortcut[] = [
  { group: "General", action: "search", keys: "Ctrl+K", description: "Focus the search bar", key: "k", primary: true },
  { group: "Panes", action: "focus-corpus", keys: "Ctrl+Shift+1", description: "Focus the side pane: the steps, the Corpus menu or the results", code: "Digit1", ctrl: true, shift: true },
  { group: "Panes", action: "focus-paper", keys: "Ctrl+Shift+2", description: "Focus the main pane: the step, the view or the paper", code: "Digit2", ctrl: true, shift: true },
  { group: "Panes", action: "focus-agent", keys: "Ctrl+Shift+3", description: "Focus the Agent pane", code: "Digit3", ctrl: true, shift: true },
  { group: "Panes", action: "toggle-side", keys: "Ctrl+Shift+8", description: "Hide or show the side pane: the steps, the Corpus menu, the results, or a dossier's files or a draft's reviews", code: "Digit8", ctrl: true, shift: true },
  { group: "Panes", action: "toggle-agent", keys: "Ctrl+Shift+9", description: "Hide or show the Agent pane", code: "Digit9", ctrl: true, shift: true },
  { group: "General", action: "home", keys: "Ctrl+Shift+0", description: "Go to the home screen", code: "Digit0", ctrl: true, shift: true },
  { group: "Panes", action: "console", keys: "Ctrl+Shift+`", description: "Open or fold the console", code: "Backquote", ctrl: true, shift: true },
  { group: "Drafts", action: "mode", keys: "Ctrl+Shift+E", description: "Switch the draft between Read and Edit", code: "KeyE", ctrl: true, shift: true },
  { group: "Drafts", keys: "Double-click, or Enter on a block", description: "Edit the draft at that line, from Read" },
  { group: "Drafts", keys: "Shift+click, or Enter on a citekey", description: "Open the cited paper at the passage matched to that sentence" },
  { group: "General", action: "help", keys: "F1", description: "Open Help", key: "F1" },
  { group: "General", action: "shortcuts", keys: "Ctrl+/", description: "Show this list of shortcuts", key: "/", primary: true },
  { group: "General", action: "escape", keys: "Esc", description: "Close a drawer or dialog, leave a text box, or clear the search; in Edit with nothing unsaved, go back to Read", key: "Escape" },
  { group: "Papers", keys: "↑ ↓ Home End Enter", description: "Move between the Paper pane's passages, and select the focused one" },
  { group: "Papers", action: "step", keys: "F3 / Shift+F3", description: "Go to the next or previous marked word, in a paper opened from a query", key: "F3", shift: "either" },
  { group: "Agent", action: "send", keys: "Ctrl+Enter", description: "Send the message from the prompt box, ask the agent about a focused passage, or run the command whose form has focus", key: "Enter", primary: true },
  { group: "Agent", action: "stop", keys: "Ctrl+.", description: "Stop the agent's turn", key: ".", primary: true },
  { group: "Agent", action: "recall", keys: "↑", description: "Recall the last message, in an empty prompt box", key: "ArrowUp" },
  { group: "Resize handles", keys: "← →", description: "Resize the pane, on a resize handle" },
  { group: "Resize handles", keys: "Enter", description: "Collapse or restore the pane, on a resize handle" },
  { group: "Resize handles", keys: "↑ ↓", description: "Make the console taller or shorter, on its resize handle" },
];

type Modifiers = Pick<KeyboardEvent, "ctrlKey" | "metaKey" | "shiftKey" | "altKey">;

function modifiersOf(row: Shortcut, platform: Platform): Modifiers {
  const primary = Boolean(row.primary);
  return {
    ctrlKey: Boolean(row.ctrl) || (primary && platform === "other"),
    metaKey: primary && platform === "mac",
    shiftKey: row.shift === true,
    altKey: false,
  };
}

function matches(event: KeyboardEvent, row: Shortcut, platform: Platform): boolean {
  if (row.code !== undefined && event.code !== row.code) return false;
  if (row.key !== undefined && event.key !== row.key) return false;
  const want = modifiersOf(row, platform);
  const names = (Object.keys(want) as (keyof Modifiers)[]).filter((name) => name !== "shiftKey" || row.shift !== "either");
  return names.every((name) => event[name] === want[name]);
}

export function match(
  event: KeyboardEvent,
  platform: Platform,
  table: readonly Shortcut[] = SHORTCUTS,
): Action | null {
  return table.find((row) => row.action !== undefined && matches(event, row, platform))?.action ?? null;
}

export function keysFor(row: Shortcut, platform: Platform): string {
  return row.primary && platform === "mac" ? row.keys.replace("Ctrl", "Cmd") : row.keys;
}

export function platformOf(nav: Navigator): Platform {
  const hinted = (nav as Navigator & { userAgentData?: { platform: string } }).userAgentData;
  // userAgentData says "macOS"; navigator.platform says "MacIntel".
  return /^mac/i.test(hinted?.platform ?? nav.platform ?? "") ? "mac" : "other";
}
