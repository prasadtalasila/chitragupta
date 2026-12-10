import type { Action } from "@/keys/shortcuts";
import type { useLayoutStore } from "@/stores/layout";
import type { useShellStore } from "@/stores/shell";

import { SCREENS } from "./screens";

// Ctrl+Shift+8 and 9: nothing below 900px, where one pane shows at a time; the side pane's drawer where it is one.
export function collapseKey(action: Action, layout: ReturnType<typeof useLayoutStore>, shell: ReturnType<typeof useShellStore>): boolean {
  if (layout.tier === "narrow") return false;
  const side = SCREENS[layout.screen].side;
  if (action === "toggle-agent") layout.setCollapsed("agent", !layout.collapsed.agent);
  else if (side === null) return false;
  else if (!layout.sideShown || layout.yielded) shell.corpusDrawerOpen = true;
  else layout.setCollapsed(side, !layout.collapsed[side]);
  return true;
}
