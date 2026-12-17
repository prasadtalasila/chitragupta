export type ActionKind = "read" | "write";

export type ActionId =
  | "status"
  | "gate"
  | "accept-finding"
  | "assemble"
  | "sync";

export interface Action {
  id: ActionId;
  label: string;
  kind: ActionKind;
  // Where the action is drawn: a stop's id.
  where: readonly string[];
  // A write lights up when the change that builds its route sets `ready` and gives it a handler and its confirmation.
  ready: boolean;
}

export const UNAVAILABLE = "Not yet available in the webapp";
// The one element each screen holds with that sentence, which every unavailable action names as its description.
export const WHY_ID = "unavailable-why";

export const ACTIONS: readonly Action[] = [
  { id: "status", label: "Status", kind: "read", where: ["assemble"], ready: true },
  { id: "gate", label: "Gate", kind: "read", where: ["assemble"], ready: true },
  { id: "accept-finding", label: "Accept finding", kind: "write", where: ["finding"], ready: true },
  { id: "assemble", label: "Assemble", kind: "write", where: ["assemble"], ready: false },
  { id: "sync", label: "Sync", kind: "write", where: ["status-bar"], ready: true },
];

export function actionsAt(where: string): Action[] {
  return ACTIONS.filter((action) => action.where.includes(where));
}

export function action(id: ActionId): Action {
  return ACTIONS.find((found) => found.id === id)!;
}

// A write with no route yet is drawn, focusable and named, and does nothing.
export function unavailable(found: Action): boolean {
  return found.kind === "write" && !found.ready;
}
