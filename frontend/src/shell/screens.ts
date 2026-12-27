import type { SidePane } from "@/layout/sizes";

export type Screen = "landing" | "corpus" | "reader" | "draft" | "book" | "dossier" | "review" | "activity";

export type Tab = "home" | "corpus" | "view" | "steps" | "draft" | "book" | "files" | "file" | "reviews" | "report" | "activity" | "agent";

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
  // Whether the side pane, which sits left of the flexible one, yields to its icon form before a tier drops.
  yields?: boolean;
  // A second tab of the screen's own below 900px, which holds the flexible pane.
  second?: Tab;
  // The tab a link with no `pane` opens below 900px, where it is not the screen's own first tab.
  start?: Tab;
}

export const SCREENS: Readonly<Record<Screen, ScreenSpec>> = {
  landing: { flex: "main", side: null, tabs: ["home", "agent"], first: "main", middle: null },
  corpus: { flex: "view", side: "menu", tabs: ["corpus", "view", "agent"], second: "view", start: "view", first: "menu", middle: "view", yields: true },
  reader: { flex: "reader", side: "list", tabs: ["home", "corpus", "agent"], first: "list", middle: "reader" },
  draft: { flex: "step", side: "rail", tabs: ["steps", "draft", "agent"], second: "draft", start: "draft", first: "rail", middle: "step", yields: true },
  book: { flex: "stop", side: "subway", tabs: ["book", "agent"], first: "subway", middle: "stop", yields: true },
  dossier: { flex: "file", side: "files", tabs: ["files", "file", "agent"], second: "file", first: "files", middle: "file", yields: true },
  review: { flex: "report", side: "files", tabs: ["reviews", "report", "agent"], second: "report", first: "files", middle: "report", yields: true },
  activity: { flex: "main", side: null, tabs: ["activity", "agent"], first: "main", middle: null },
};

export const TAB_TITLES: Readonly<Record<Tab, string>> = { home: "Home", corpus: "Corpus", view: "View", steps: "Steps", draft: "Draft", book: "Book", files: "Files", file: "File", reviews: "Reviews", report: "Report", activity: "Activity", agent: "Agent" };

const OWN: Partial<Record<Screen, Tab>> = { landing: "home", activity: "activity", draft: "steps", book: "book", dossier: "files", review: "reviews" };

// The screen's own first tab below 900px; Corpus for the screens that list papers.
export function ownTab(screen: Screen): Tab {
  return OWN[screen] ?? "corpus";
}

// The narrow tier's tab that holds the flexible pane.
export function mainTab(screen: Screen): Tab {
  return SCREENS[screen].second ?? ownTab(screen);
}

// The narrow tier's tab an address opens; one that is no tab of the screen's, or none, opens its first.
export function shownTab(screen: Screen, named: unknown): Tab {
  const { second, start } = SCREENS[screen];
  const own = ownTab(screen);
  return (["agent", own, second] as const).find((tab) => tab !== undefined && tab === named) ?? start ?? own;
}

// The narrow tier's tab for a pane, undefined where it is the tab a link with no `pane` opens.
export function tabOf(pane: string, screen: Screen): Tab | undefined {
  const spec = SCREENS[screen];
  const found = pane === "agent" ? "agent" : spec.second && pane === spec.flex ? spec.second : ownTab(screen);
  return found === (spec.start ?? ownTab(screen)) ? undefined : found;
}

export function screenOf(meta: unknown): Screen {
  const named = (meta as { screen?: unknown } | null)?.screen;
  return (Object.keys(SCREENS) as Screen[]).find((screen) => screen === named) ?? "landing";
}
