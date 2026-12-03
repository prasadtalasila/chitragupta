import { focusPane } from "@/shell/panes";

export const SEARCH_BOX = "data-search-box";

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

// Back where focus was before the box, or to the Paper pane when that element is gone or cannot take it.
export function leaveSearch(): void {
  const target = returnTo?.isConnected ? returnTo : null;
  returnTo = null;
  target?.focus();
  if (target === null || document.activeElement !== target) focusPane("paper");
}
