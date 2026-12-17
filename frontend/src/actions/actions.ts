export type ActionKind = "read" | "write";

export type ActionId = "accept-finding" | "sync";

export interface Action {
  id: ActionId;
  label: string;
  kind: ActionKind;
  // A write lights up when the change that builds its route sets `ready` and gives it a handler and its confirmation.
  ready: boolean;
}

export const UNAVAILABLE = "Not yet available in the webapp";
// The one element each screen holds with that sentence, which every unavailable action names as its description.
export const WHY_ID = "unavailable-why";

export const ACTIONS: readonly Action[] = [
  { id: "accept-finding", label: "Accept finding", kind: "write", ready: true },
  { id: "sync", label: "Sync", kind: "write", ready: true },
];

export function action(id: ActionId): Action {
  return ACTIONS.find((found) => found.id === id)!;
}

// A write with no route yet is drawn, focusable and named, and does nothing.
export function unavailable(found: Action): boolean {
  return found.kind === "write" && !found.ready;
}
