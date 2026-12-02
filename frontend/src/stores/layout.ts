import { defineStore } from "pinia";

import { DEFAULTS, MINIMUMS, parseWidth, type SidePane, STRIP } from "@/layout/sizes";
import { type Tier, tierFor } from "@/layout/tiers";
import { readItem, storageOf, writeItem } from "@/lib/storage";

const SCREEN = "workspace";

export const AGENT_KEY = "chitragupta.layout.agent";

// The Agent's width is shared by every screen, so the conversation does not rewrap on navigating.
export function paneKey(pane: SidePane): string {
  return pane === "agent" ? AGENT_KEY : `chitragupta.layout.${SCREEN}.${pane}`;
}

export function collapsedKey(pane: SidePane): string {
  return `chitragupta.layout.${SCREEN}.${pane}.collapsed`;
}

function local(): Storage | null {
  return storageOf(window, "localStorage");
}

function savedWidth(pane: SidePane): number {
  return parseWidth(readItem(local(), paneKey(pane)), DEFAULTS[pane]);
}

function savedCollapsed(pane: SidePane): boolean {
  return readItem(local(), collapsedKey(pane)) === "true";
}

export const useLayoutStore = defineStore("layout", {
  state: () => ({
    width: window.innerWidth,
    widths: { corpus: savedWidth("corpus"), agent: savedWidth("agent") },
    collapsed: { corpus: savedCollapsed("corpus"), agent: savedCollapsed("agent") },
  }),
  getters: {
    tier(state): Tier {
      const px = (pane: SidePane) => (state.collapsed[pane] ? STRIP : state.widths[pane]);
      return tierFor(state.width, px("corpus"), px("agent"));
    },
  },
  actions: {
    setWidth(width: number): void {
      this.width = width;
    },
    // Reka snaps a pane below its minimum to the strip; halfway is its own rule, and it leaves
    // room for the float error its px conversion adds (40.00000000032 for a 40px strip).
    resize(pane: SidePane, px: number): void {
      const collapsed = px < (STRIP + MINIMUMS[pane]) / 2;
      if (collapsed !== this.collapsed[pane]) this.setCollapsed(pane, collapsed);
      if (collapsed) return;
      this.widths[pane] = Math.round(px);
      writeItem(local(), paneKey(pane), String(this.widths[pane]));
    },
    setCollapsed(pane: SidePane, collapsed: boolean): void {
      this.collapsed[pane] = collapsed;
      writeItem(local(), collapsedKey(pane), String(collapsed));
    },
  },
});
