import type { Action } from "@/keys/shortcuts";
import type { useLayoutStore } from "@/stores/layout";
import type { useShellStore } from "@/stores/shell";

import { SCREENS } from "./screens";

// Whether the screen's side pane is in its drawer: it does not stand beside the main one, or it gave way for want of room.
export const inDrawer = (layout: ReturnType<typeof useLayoutStore>): boolean => !layout.sideShown || layout.yielded;

// Ctrl+Shift+8 and 9: nothing below 900px, where one pane shows at a time; the side pane's drawer where it is one.
export function collapseKey(action: Action, layout: ReturnType<typeof useLayoutStore>, shell: ReturnType<typeof useShellStore>): boolean {
  if (layout.tier === "narrow") return false;
  const side = SCREENS[layout.screen].side;
  if (action === "toggle-agent") layout.setCollapsed("agent", !layout.collapsed.agent);
  else if (side === null) return false;
  else if (inDrawer(layout)) shell.corpusDrawerOpen = true;
  else layout.setCollapsed(side, !layout.collapsed[side]);
  return true;
}
