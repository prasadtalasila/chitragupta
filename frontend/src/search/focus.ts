import { focusPane } from "@/shell/panes";

export const SEARCH_BOX = "data-search-box";

// Sent to the Paper pane's feed: go to the passage of a search match.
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

// The box and its Find | Query switch: on a phone they are inside a pane, but never part of what it shows.
export function inSearchBar(element: Element | null): boolean {
  return Boolean(element?.closest('[role="search"]')?.querySelector(`[${SEARCH_BOX}]`));
}

export function focusSearchBox(): void {
  document.querySelector<HTMLElement>(`[${SEARCH_BOX}]`)?.focus();
}

export function cameFrom(from: EventTarget | null): void {
  returnTo = from instanceof HTMLElement && !from.closest('[role="search"]') ? from : null;
}

// Back where focus was before the box, else the Paper pane, else the screen's heading.
export function leaveSearch(): void {
  const target = returnTo?.isConnected ? returnTo : null;
  returnTo = null;
  target?.focus();
  if (target === null || document.activeElement !== target) focusPane("paper");
  if (isSearchBox(document.activeElement)) document.querySelector<HTMLElement>("[data-screen-heading]")?.focus();
}
