export type Platform = "mac" | "other";

export type Action = "focus-corpus" | "focus-paper" | "focus-agent" | "escape";

export interface Shortcut {
  action: Action;
  keys: string;
  description: string;
  code?: string;
  key?: string;
  // Ctrl everywhere, even on macOS, where Cmd+Shift+3 takes a screenshot.
  ctrl?: boolean;
  // Ctrl, or Cmd on macOS.
  primary?: boolean;
  shift?: boolean;
}

// #1261's table. The pane shortcuts match by code: Shift+1 is "!" on a US layout and other characters elsewhere.
export const SHORTCUTS: readonly Shortcut[] = [
  { action: "focus-corpus", keys: "Ctrl+Shift+1", description: "Focus the Corpus pane", code: "Digit1", ctrl: true, shift: true },
  { action: "focus-paper", keys: "Ctrl+Shift+2", description: "Focus the Paper pane", code: "Digit2", ctrl: true, shift: true },
  { action: "focus-agent", keys: "Ctrl+Shift+3", description: "Focus the Agent pane", code: "Digit3", ctrl: true, shift: true },
  { action: "escape", keys: "Esc", description: "Close a drawer or dialog, or leave a text box", key: "Escape" },
];

type Modifiers = Pick<KeyboardEvent, "ctrlKey" | "metaKey" | "shiftKey" | "altKey">;

function modifiersOf(row: Shortcut, platform: Platform): Modifiers {
  const primary = Boolean(row.primary);
  return {
    ctrlKey: Boolean(row.ctrl) || (primary && platform === "other"),
    metaKey: primary && platform === "mac",
    shiftKey: Boolean(row.shift),
    altKey: false,
  };
}

function matches(event: KeyboardEvent, row: Shortcut, platform: Platform): boolean {
  if (row.code !== undefined && event.code !== row.code) return false;
  if (row.key !== undefined && event.key !== row.key) return false;
  const want = modifiersOf(row, platform);
  return (Object.keys(want) as (keyof Modifiers)[]).every((name) => event[name] === want[name]);
}

export function match(
  event: KeyboardEvent,
  platform: Platform,
  table: readonly Shortcut[] = SHORTCUTS,
): Action | null {
  return table.find((row) => matches(event, row, platform))?.action ?? null;
}

export function platformOf(nav: Navigator): Platform {
  const hinted = (nav as Navigator & { userAgentData?: { platform: string } }).userAgentData;
  // userAgentData says "macOS"; navigator.platform says "MacIntel".
  return /^mac/i.test(hinted?.platform ?? nav.platform ?? "") ? "mac" : "other";
}
