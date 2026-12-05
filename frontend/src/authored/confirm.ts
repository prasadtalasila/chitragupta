import type { Body } from "@/api/authored";
import type { AuthoredResult } from "@/api/generated/api/authored";
import type { GatePayload } from "@/api/generated/draft/gate";
import { gateLines, type Shown } from "@/actions/lines";
import { type ConfirmOptions, useConfirmStore } from "@/stores/confirm";

// The one way the page posts a tier-4 route: it asks the server what the write does, shows it, and posts only on the
// dialog's primary button. Null: the person cancelled, and nothing was sent.
export function confirmThen(route: string, body: Body, options: ConfirmOptions): Promise<AuthoredResult | null> {
  return useConfirmStore().open(route, body, options);
}

export function authoredShown(result: AuthoredResult, done: string): Shown {
  const notes = (result.payload.notes as string[] | undefined) ?? [];
  const snapshot = result.snapshot ? [`A snapshot was taken first: ${result.snapshot}.`] : [];
  // The wrapper's schema holds the gate's shape; only its verb is a plain string there.
  const gate = result.gate ? gateLines(result.gate as GatePayload) : [];
  return { lines: [...(notes.length ? notes : [done]), ...snapshot, ...gate], files: [] };
}
