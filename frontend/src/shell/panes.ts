import type { LocationQueryValue } from "vue-router";

export type Pane = "corpus" | "paper" | "agent";

export const PANES: readonly Pane[] = ["corpus", "paper", "agent"];

export const TITLES: Readonly<Record<Pane, string>> = { corpus: "Corpus", paper: "Paper", agent: "Agent" };

export function hostId(tier: string, pane: Pane): string {
  return `host-${tier}-${pane}`;
}

export function paneOf(query: LocationQueryValue | LocationQueryValue[] | undefined): Pane {
  return PANES.find((pane) => pane === query) ?? "agent";
}

// A pane may name the control its shortcut lands on, such as the Agent's prompt box.
export function focusPane(pane: Pane): void {
  const section = document.querySelector<HTMLElement>(`[data-pane="${pane}"]`);
  (section?.querySelector<HTMLElement>("[data-pane-focus]") ?? section)?.focus();
}

export function isTextEntry(element: Element | null): element is HTMLElement {
  if (!(element instanceof HTMLElement)) return false;
  return element.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(element.tagName);
}
