import type { SidePane } from "@/layout/sizes";

export type Screen = "landing" | "explorer" | "reader" | "draft" | "book" | "commands" | "topics";

export type Tab = "home" | "corpus" | "paper" | "steps" | "draft" | "book" | "commands" | "topics" | "agent";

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
  // Whether the side pane sits left of the flexible one, and yields to its icon form before a tier drops.
  before?: boolean;
  yields?: boolean;
  // A second tab of the screen's own below 900px, which holds the flexible pane.
  second?: Tab;
}

export const SCREENS: Readonly<Record<Screen, ScreenSpec>> = {
  landing: { flex: "main", side: null, tabs: ["home", "corpus", "agent"], first: "main", middle: null },
  explorer: { flex: "table", side: "detail", tabs: ["home", "corpus", "agent"], first: "table", middle: "detail" },
  reader: { flex: "reader", side: "list", before: true, tabs: ["home", "corpus", "agent"], first: "list", middle: "reader" },
  draft: { flex: "step", side: "rail", tabs: ["steps", "draft", "agent"], second: "draft", first: "rail", middle: "step", before: true, yields: true },
  book: { flex: "stop", side: "subway", tabs: ["book", "agent"], first: "subway", middle: "stop", before: true, yields: true },
  commands: { flex: "view", side: "commands", tabs: ["commands", "agent"], first: "commands", middle: "view", before: true },
  topics: { flex: "topics", side: "inspector", tabs: ["home", "topics", "agent"], first: "topics", middle: "inspector" },
};

export const TAB_TITLES: Readonly<Record<Tab, string>> = { home: "Home", corpus: "Corpus", paper: "Paper", steps: "Steps", draft: "Draft", book: "Book", commands: "Commands", topics: "Topics", agent: "Agent" };

export function screenOf(meta: unknown): Screen {
  const named = (meta as { screen?: unknown } | null)?.screen;
  return (Object.keys(SCREENS) as Screen[]).find((screen) => screen === named) ?? "landing";
}
