import { ref } from "vue";

import { dismissStyle, restoreStyle } from "@/api/draftText";
import type { Dismissal } from "@/api/generated/draft/style";
import { writeProblem } from "@/api/problems";
import { useConsoleStore } from "@/stores/console";

// A finding, or a dismissal whose finding is gone.
interface Dismissable {
  id: string;
  dismissed?: Dismissal;
}

export const dismissalSays = (when: Dismissal) => `dismissed ${when.date}${when.reason ? `: ${when.reason}` : ""}`;

// Dismissing a style finding and bringing it back, one at a time. `done`: the server took it.
export function useDismissals(draft: () => string, done: (id: string, dismissal: Dismissal | null) => void, language: () => string = () => "") {
  // Each lasts until the next style run, which replaces the findings.
  const changed = ref(new Map<string, Dismissal | null>());
  // The finding whose reason is being typed.
  const dismissing = ref<string | null>(null);
  const reason = ref("");
  const busy = ref(false);
  const problem = ref<{ id: string; text: string } | null>(null);

  const dismissalOf = (card: Dismissable) => (changed.value.has(card.id) ? changed.value.get(card.id) : card.dismissed);

  function forget(): void {
    changed.value = new Map();
    dismissing.value = null;
    problem.value = null;
  }

  function startDismiss(card: Dismissable): void {
    dismissing.value = card.id;
    reason.value = "";
  }

  // Whether the server took it.
  async function send(id: string, verb: string, write: () => Promise<{ payload: object; dismissal: Dismissal | null }>): Promise<boolean> {
    busy.value = true;
    problem.value = null;
    try {
      const { payload, dismissal } = await write();
      useConsoleStore().payload(payload, false);
      changed.value = new Map(changed.value).set(id, dismissal);
      dismissing.value = null;
      done(id, dismissal);
      return true;
    } catch (error) {
      useConsoleStore().refused(verb, error, false);
      problem.value = { id, text: writeProblem(error) };
      return false;
    } finally {
      busy.value = false;
    }
  }

  function dismiss(card: Dismissable): Promise<boolean> {
    return send(card.id, "draft style dismiss", async () => {
      const payload = await dismissStyle(draft(), card.id, reason.value.trim(), language());
      return { payload, dismissal: { reason: payload.dismissed.reason, date: payload.dismissed.date } };
    });
  }

  function restore(card: Dismissable): Promise<boolean> {
    return send(card.id, "draft style restore", async () => ({ payload: await restoreStyle(draft(), card.id), dismissal: null }));
  }

  return { dismissalOf, dismissing, reason, busy, problem, forget, startDismiss, dismiss, restore };
}
