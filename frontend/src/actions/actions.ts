export type ActionKind = "read" | "write";

export type ActionId =
  | "status"
  | "check-outline"
  | "gate"
  | "show-agenda"
  | "synthesis"
  | "spec-status"
  | "show-outline"
  | "snapshot"
  | "outline-from-draft"
  | "edit"
  | "references"
  | "render"
  | "redline"
  | "evidence"
  | "rerun-agenda"
  | "recheck-agenda"
  | "accept-finding"
  | "sign-outline"
  | "accept-chapter"
  | "assemble"
  | "sync";

export interface Action {
  id: ActionId;
  label: string;
  kind: ActionKind;
  // Where the action is drawn: a stage's or a stop's id, or "chapter" for a book's chapter.
  where: readonly string[];
  // A write lights up when the change that builds its route sets `ready` and gives it a handler and its confirmation.
  ready: boolean;
}

const STAGES = ["scope", "evidence", "outline", "draft", "check", "output"] as const;
const STOPS = ["spec", "signoff_1", "chapters", "assemble", "signoff_2"] as const;

export const UNAVAILABLE = "Not yet available in the webapp";
// The one element each screen holds with that sentence, which every unavailable action names as its description.
export const WHY_ID = "unavailable-why";

export const ACTIONS: readonly Action[] = [
  { id: "status", label: "Status", kind: "read", where: [...STAGES, ...STOPS, "chapter"], ready: true },
  { id: "check-outline", label: "Check outline", kind: "read", where: ["outline"], ready: true },
  { id: "gate", label: "Gate", kind: "read", where: ["outline", "draft", "check", "chapter", "assemble"], ready: true },
  { id: "show-agenda", label: "Show agenda", kind: "read", where: ["check", "chapter"], ready: true },
  { id: "synthesis", label: "Synthesis", kind: "read", where: ["check"], ready: true },
  { id: "spec-status", label: "Spec status", kind: "read", where: ["spec", "signoff_1"], ready: true },
  { id: "show-outline", label: "Show outline", kind: "read", where: ["spec", "signoff_1"], ready: true },
  { id: "snapshot", label: "Snapshot", kind: "write", where: STAGES, ready: true },
  { id: "outline-from-draft", label: "Outline from draft", kind: "write", where: ["outline"], ready: true },
  { id: "edit", label: "Edit", kind: "write", where: ["draft"], ready: true },
  { id: "render", label: "Render", kind: "write", where: ["output"], ready: true },
  { id: "redline", label: "Redline", kind: "write", where: ["output"], ready: true },
  { id: "evidence", label: "Evidence", kind: "write", where: ["output"], ready: true },
  { id: "references", label: "References", kind: "write", where: ["output"], ready: true },
  { id: "rerun-agenda", label: "Rerun agenda", kind: "write", where: ["check"], ready: true },
  { id: "recheck-agenda", label: "Recheck agenda", kind: "write", where: ["check"], ready: true },
  { id: "accept-finding", label: "Accept finding", kind: "write", where: ["finding"], ready: false },
  { id: "sign-outline", label: "Sign the outline", kind: "write", where: ["signoff_1"], ready: true },
  { id: "accept-chapter", label: "Accept chapter", kind: "write", where: ["chapter"], ready: true },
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
