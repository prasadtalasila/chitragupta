import type { SidePane } from "@/layout/sizes";

export type Screen = "landing" | "explorer" | "reader" | "workspace";

export type Tab = "home" | "corpus" | "paper" | "agent";

export interface ScreenSpec {
  // The pane that absorbs window changes; it never collapses.
  flex: string;
  // The third pane at 1200px and up, which a Sheet holds from 900px.
  side: SidePane | null;
  // The tabs below 900px, the Agent always last.
  tabs: readonly Tab[];
  // The pane Ctrl+Shift+1/2 focus; null where the screen has no such pane.
  first: string;
  middle: string | null;
}

export const SCREENS: Readonly<Record<Screen, ScreenSpec>> = {
  landing: { flex: "main", side: null, tabs: ["home", "corpus", "agent"], first: "main", middle: null },
  explorer: { flex: "table", side: "detail", tabs: ["home", "corpus", "agent"], first: "table", middle: "detail" },
  reader: { flex: "reader", side: "list", tabs: ["home", "corpus", "agent"], first: "list", middle: "reader" },
  workspace: { flex: "paper", side: "corpus", tabs: ["corpus", "paper", "agent"], first: "corpus", middle: "paper" },
};

export const TAB_TITLES: Readonly<Record<Tab, string>> = { home: "Home", corpus: "Corpus", paper: "Paper", agent: "Agent" };

export function screenOf(meta: unknown): Screen {
  const named = (meta as { screen?: unknown } | null)?.screen;
  return (Object.keys(SCREENS) as Screen[]).find((screen) => screen === named) ?? "workspace";
}
