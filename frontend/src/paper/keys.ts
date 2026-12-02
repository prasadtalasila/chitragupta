import type { Action } from "@/keys/shortcuts";

export const ASK_EVENT = "ask-passage";

// Ctrl+Enter's second target: inside a passage it asks the agent, through the reader that owns the passage.
export function passageKey(action: Action, active: Element | null): boolean {
  const passage = action === "send" ? active?.closest("[data-passage]") : null;
  if (!passage) return false;
  passage.dispatchEvent(new CustomEvent(ASK_EVENT, { bubbles: true }));
  return true;
}
