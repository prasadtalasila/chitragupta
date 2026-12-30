import { defineStore } from "pinia";

import { clamped, DEFAULTS, fitted, foldedWidth, ICON, MINIMUMS, parseWidth, type SidePane } from "@/layout/sizes";
import { fit, HANDLE, HOME_COLUMNS, PAPER_MIN, ROOMY_BAR, type Tier, yieldsAt } from "@/layout/tiers";
import { readItem, storageOf, writeItem } from "@/lib/storage";
import { type Screen, SCREENS } from "@/shell/screens";

export const AGENT_KEY = "chitragupta.layout.agent";
export const CONSOLE_OPEN_KEY = "chitragupta.layout.console.open";
export const CONSOLE_HEIGHT_KEY = "chitragupta.layout.console.height";
export const CONSOLE_HEIGHT = 200;
export const CONSOLE_MIN = 80;

// Each side pane but the Agent belongs to one screen.
const HOME: Readonly<Record<Exclude<SidePane, "agent">, Screen>> = {
  list: "reader",
  rail: "draft",
  subway: "book",
  menu: "corpus",
  profiles: "profiles",
  files: "dossier",
};
const SIDES = Object.keys(DEFAULTS) as SidePane[];

// The Agent's width is shared by every screen, so the conversation does not rewrap on navigating.
export function paneKey(pane: SidePane): string {
  return pane === "agent" ? AGENT_KEY : `chitragupta.layout.${HOME[pane]}.${pane}`;
}

// A collapse is per screen, the Agent's and the shared file list's included.
export function collapsedKey(pane: SidePane, screen: Screen = "landing"): string {
  return `chitragupta.layout.${pane === "agent" || pane === "files" ? screen : HOME[pane]}.${pane}.collapsed`;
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
    consoleOpen: readItem(local(), CONSOLE_OPEN_KEY) === "true",
    // On the narrow tier the console is a fold bar until a person opens it there; never saved.
    narrowConsoleOpen: false,
    consoleHeight: Math.max(CONSOLE_MIN, parseWidth(readItem(local(), CONSOLE_HEIGHT_KEY), CONSOLE_HEIGHT)),
    columnHeight: null as number | null,
    // The pane whose handle a person works. Reka also reports the layout it refits to a group whose width changed
    // before the shell's, collapsing panes on the way to another tier, and the work column's group when the Agent's
    // handle moves; only a person's resize of a pane by its own handle is saved.
    handling: null as SidePane | null,
    // The yield a pointer drag began with, kept until it ends: a change of it lays the group out afresh, which drops
    // the drag.
    heldYield: null as boolean | null,
  }),
  getters: {
    consoleMax: (state): number => (state.columnHeight === null ? Infinity : Math.max(CONSOLE_MIN, Math.floor(state.columnHeight / 2))),
    consoleShownHeight(state): number {
      return Math.min(state.consoleHeight, this.consoleMax);
    },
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
      return fit(state.width, side, MINIMUMS.agent);
    },
    roomyBar: (state): boolean => state.width >= ROOMY_BAR,
    // The side panes in this tier's group, each with its handle.
    beside(state): SidePane[] {
      const side = SCREENS[state.screen].side;
      if (this.tier === "narrow") return [];
      if (this.tier !== "wide" || side === null) return ["agent"];
      return [side, "agent"];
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
    homeColumns(state): boolean {
      return state.width - this.px.agent - HANDLE >= HOME_COLUMNS;
    },
    consoleShown(state): boolean {
      return this.tier === "narrow" ? state.narrowConsoleOpen : state.consoleOpen;
    },
    // Whether the side pane is in the work column's group beside the flexible pane.
    sideShown(state): boolean {
      return this.tier === "wide" && SCREENS[state.screen].side !== null;
    },
    // The work column's minimum in px: the side pane's own minimum, or its icon form, beside the flexible pane's. It
    // reads no saved width, so no drag changes it: a change of a minimum lays its group out afresh, dropping the drag.
    workMin(state): number {
      const side = SCREENS[state.screen].side;
      return (this.sideShown ? (this.yielded ? ICON : MINIMUMS[side!]) + HANDLE : 0) + PAPER_MIN;
    },
  },
  actions: {
    setWidth(width: number): void {
      if (width !== this.width) this.heldYield = null;
      this.width = width;
    },
    setScreen(screen: Screen): void {
      this.screen = screen;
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
    handle(handling: SidePane | null): void {
      this.handling = handling;
    },
    holdYield(held: boolean): void {
      this.heldYield = held ? this.yielded : null;
    },
    // `save`: the person's own choice, kept for next time; a run that opens it is not one.
    setConsoleOpen(open: boolean, save = true): void {
      if (this.tier === "narrow") {
        this.narrowConsoleOpen = open;
        return;
      }
      this.consoleOpen = open;
      if (save) writeItem(local(), CONSOLE_OPEN_KEY, String(open));
    },
    setConsoleHeight(px: number): void {
      this.consoleHeight = Math.min(this.consoleMax, Math.max(CONSOLE_MIN, Math.round(px)));
      writeItem(local(), CONSOLE_HEIGHT_KEY, String(this.consoleHeight));
    },
    setCollapsed(pane: SidePane, collapsed: boolean): void {
      const key = collapsedKey(pane, this.screen);
      this.folds[key] = collapsed;
      writeItem(local(), key, String(collapsed));
    },
  },
});
