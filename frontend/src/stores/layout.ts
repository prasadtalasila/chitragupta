import { defineStore } from "pinia";

import { clamped, DEFAULTS, fitted, foldedWidth, ICON, MINIMUMS, parseWidth, type SidePane, toPercent } from "@/layout/sizes";
import { fit, HANDLE, PAPER_MIN, type Tier, yieldsAt } from "@/layout/tiers";
import { readItem, storageOf, writeItem } from "@/lib/storage";
import { type Screen, SCREENS } from "@/shell/screens";

export const AGENT_KEY = "chitragupta.layout.agent";

// Each side pane but the Agent belongs to one screen.
const HOME: Readonly<Record<Exclude<SidePane, "agent">, Screen>> = {
  corpus: "draft",
  list: "reader",
  detail: "explorer",
  rail: "draft",
  subway: "book",
  commands: "commands",
  inspector: "topics",
};
const SIDES = Object.keys(DEFAULTS) as SidePane[];

// The Agent's width is shared by every screen, so the conversation does not rewrap on navigating.
export function paneKey(pane: SidePane): string {
  return pane === "agent" ? AGENT_KEY : `chitragupta.layout.${HOME[pane]}.${pane}`;
}

// A collapse is per screen, the Agent's included.
export function collapsedKey(pane: SidePane, screen: Screen = "landing"): string {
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
    screen: "landing" as Screen,
    widths: savedWidths(),
    folds: savedFolds(),
    // Px minimums held while a handle is in use, so a drag moves only the handle's two neighbours.
    pins: {} as Record<string, number>,
    // Set while a person works a handle. Reka also reports the layout it refits to a group whose width changed
    // before the shell's, collapsing panes on the way to another tier; only a person's resize is saved.
    handling: false,
    // The yield a pointer drag began with, kept until it ends: a change of it lays the group out afresh, which drops
    // the drag before the panes beyond its handle can be put back.
    heldYield: null as boolean | null,
    // A second side pane inside the first, as the Outline step's Corpus list beside the rail.
    inner: null as SidePane | null,
  }),
  getters: {
    collapsed(state): Record<SidePane, boolean> {
      return Object.fromEntries(SIDES.map((pane) => [pane, Boolean(state.folds[collapsedKey(pane, state.screen)])])) as Record<SidePane, boolean>;
    },
    // Clamped to each minimum, before anything is fitted beside the flexible pane.
    clampedPx(state): Record<SidePane, number> {
      return Object.fromEntries(SIDES.map((pane) => [pane, clamped(pane, state.widths[pane], this.collapsed[pane])])) as Record<SidePane, number>;
    },
    // From the minimums alone, a yielding pane's being its icon form, so no saved width can put a pane in the drawer.
    tier(state): Tier {
      const spec = SCREENS[state.screen];
      const side = spec.side === null ? 0 : spec.yields ? ICON : MINIMUMS[spec.side];
      const inner = state.inner === null ? 0 : MINIMUMS[state.inner] + HANDLE;
      return fit(state.width, side + inner, MINIMUMS.agent);
    },
    // The side panes in this tier's group, each with its handle.
    beside(state): SidePane[] {
      const side = SCREENS[state.screen].side;
      if (this.tier === "narrow") return [];
      if (this.tier !== "wide" || side === null) return ["agent"];
      return state.inner === null ? [side, "agent"] : [side, state.inner, "agent"];
    },
    yielded(state): boolean {
      if (state.heldYield !== null) return state.heldYield;
      if (!SCREENS[state.screen].yields) return false;
      const taken = this.beside.reduce((sum, pane) => sum + this.clampedPx[pane] + HANDLE, 0);
      return yieldsAt(this.tier, state.width, taken);
    },
    // Fitted to what the flexible pane's minimum leaves, for the layout only: the saved width stays what the person
    // chose. A yielded pane keeps its icon form and the rest share what is left.
    px(state): Record<SidePane, number> {
      const side = SCREENS[state.screen].side;
      const shown = this.yielded ? this.beside.filter((pane) => pane !== side) : this.beside;
      const room = state.width - this.beside.length * HANDLE - (this.yielded ? ICON : 0) - PAPER_MIN;
      return fitted(this.clampedPx, shown, room);
    },
    // A flexible pane's minimum, as Reka's percentage of the group, whose width leaves out the handles.
    flexMin(state): (id: string) => number {
      return (id) => toPercent(state.pins[id] ?? PAPER_MIN, state.width - this.beside.length * HANDLE);
    },
  },
  actions: {
    setWidth(width: number): void {
      if (width !== this.width) {
        this.pins = {};
        this.heldYield = null;
      }
      this.width = width;
    },
    setScreen(screen: Screen): void {
      this.screen = screen;
    },
    setInner(pane: SidePane | null): void {
      this.inner = pane;
    },
    // Reka snaps a pane below its minimum to the strip; halfway is its own rule, and it leaves
    // room for the float error its px conversion adds (40.00000000032 for a 40px strip).
    resize(pane: SidePane, px: number): void {
      const collapsed = px < (foldedWidth(pane) + MINIMUMS[pane]) / 2;
      if (collapsed !== this.collapsed[pane]) this.setCollapsed(pane, collapsed);
      if (collapsed) return;
      this.widths[pane] = Math.round(px);
      writeItem(local(), paneKey(pane), String(this.widths[pane]));
    },
    handle(handling: boolean): void {
      this.handling = handling;
    },
    holdYield(held: boolean): void {
      this.heldYield = held ? this.yielded : null;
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
