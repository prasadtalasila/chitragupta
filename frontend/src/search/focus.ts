import { focusPane, type Pane } from "@/shell/panes";

export const SEARCH_BOX = "data-search-box";

// Sent to the Paper pane's feed or the Corpus pane's list: go to the passage or row of a search match.
export const STEP_EVENT = "search-step";

export interface StepDetail {
  index: number;
  focus: boolean;
}

// A plain element, never a store's: a reactive proxy of a DOM node cannot take focus.
let returnTo: HTMLElement | null = null;

export function isSearchBox(element: Element | null): boolean {
  return element instanceof HTMLElement && element.hasAttribute(SEARCH_BOX);
}

export function focusSearchBox(): void {
  document.querySelector<HTMLElement>(`[${SEARCH_BOX}]`)?.focus();
}

export function cameFrom(from: EventTarget | null): void {
  returnTo = from instanceof HTMLElement && !from.closest('[role="search"]') ? from : null;
}

// Back where focus was before the box, else the step pane, else the Paper pane: a step pane in a closed drawer
// cannot take focus.
export function leaveSearch(stepPane: Pane): void {
  const target = returnTo?.isConnected ? returnTo : null;
  returnTo = null;
  target?.focus();
  if (target !== null && document.activeElement === target) return;
  focusPane(stepPane);
  if (!document.activeElement?.closest(`[data-pane="${stepPane}"]`)) focusPane("paper");
}
