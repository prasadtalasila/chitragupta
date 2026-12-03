import { defineStore } from "pinia";

import { clamped, DEFAULTS, fitted, MINIMUMS, parseWidth, type SidePane, STRIP, toPercent } from "@/layout/sizes";
import { fit, HANDLE, PAPER_MIN, type Tier } from "@/layout/tiers";
import { readItem, storageOf, writeItem } from "@/lib/storage";
import { type Screen, SCREENS } from "@/shell/screens";

export const AGENT_KEY = "chitragupta.layout.agent";

// Each side pane but the Agent belongs to one screen.
const HOME: Readonly<Record<Exclude<SidePane, "agent">, Screen>> = { corpus: "workspace", list: "reader", detail: "explorer" };
const SIDES = Object.keys(DEFAULTS) as SidePane[];

// The Agent's width is shared by every screen, so the conversation does not rewrap on navigating.
export function paneKey(pane: SidePane): string {
  return pane === "agent" ? AGENT_KEY : `chitragupta.layout.${HOME[pane]}.${pane}`;
}

// A collapse is per screen, the Agent's included.
export function collapsedKey(pane: SidePane, screen: Screen = "workspace"): string {
  return `chitragupta.layout.${pane === "agent" ? screen : HOME[pane]}.${pane}.collapsed`;
}

function local(): Storage | null {
  return storageOf(window, "localStorage");
}

function savedWidths(): Record<SidePane, number> {
  return Object.fromEntries(SIDES.map((pane) => [pane, parseWidth(readItem(local(), paneKey(pane)), DEFAULTS[pane])])) as Record<SidePane, number>;
}

function savedFolds(): Record<string, boolean> {
  const keys = (Object.keys(SCREENS) as Screen[]).flatMap((screen) => SIDES.map((pane) => collapsedKey(pane, screen)));
  return Object.fromEntries([...new Set(keys)].map((key) => [key, readItem(local(), key) === "true"]));
}

export const useLayoutStore = defineStore("layout", {
  state: () => ({
    width: window.innerWidth,
    screen: "workspace" as Screen,
    widths: savedWidths(),
    folds: savedFolds(),
    // Px minimums held while a handle is in use, so a drag moves only the handle's two neighbours.
    pins: {} as Record<string, number>,
  }),
  getters: {
    collapsed(state): Record<SidePane, boolean> {
      return Object.fromEntries(SIDES.map((pane) => [pane, Boolean(state.folds[collapsedKey(pane, state.screen)])])) as Record<SidePane, boolean>;
    },
    // From the minimums alone, so no saved width can put a pane in the drawer.
    tier(state): Tier {
      const side = SCREENS[state.screen].side;
      return fit(state.width, side === null ? 0 : MINIMUMS[side], MINIMUMS.agent);
    },
    // The side panes in this tier's group, each with its handle.
    beside(state): SidePane[] {
      const side = SCREENS[state.screen].side;
      if (this.tier === "narrow") return [];
      return this.tier === "wide" && side !== null ? [side, "agent"] : ["agent"];
    },
    // The width left for the side panes in this tier's group beside the flexible pane's minimum.
    room(state): number {
      return state.width - this.beside.length * HANDLE - PAPER_MIN;
    },
    // Clamped to each minimum and to what the flexible pane's minimum leaves, for the layout only: the saved
    // width stays what the person chose.
    px(state): Record<SidePane, number> {
      const px = Object.fromEntries(SIDES.map((pane) => [pane, clamped(pane, state.widths[pane], this.collapsed[pane])]));
      return fitted(px as Record<SidePane, number>, this.beside, this.room);
    },
    // A flexible pane's minimum, as Reka's percentage of the group, whose width leaves out the handles.
    flexMin(state): (id: string) => number {
      return (id) => toPercent(state.pins[id] ?? PAPER_MIN, state.width - this.beside.length * HANDLE);
    },
  },
  actions: {
    setWidth(width: number): void {
      if (width !== this.width) this.pins = {};
      this.width = width;
    },
    setScreen(screen: Screen): void {
      this.screen = screen;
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
    pin(pins: Record<string, number>): void {
      this.pins = pins;
    },
    unpin(): void {
      this.pins = {};
    },
    setCollapsed(pane: SidePane, collapsed: boolean): void {
      const key = collapsedKey(pane, this.screen);
      this.folds[key] = collapsed;
      writeItem(local(), key, String(collapsed));
    },
  },
});
