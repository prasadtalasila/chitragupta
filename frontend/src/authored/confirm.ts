import type { Body } from "@/api/authored";
import { Refusal } from "@/api/client";
import type { AuthoredResult } from "@/api/generated/api/authored";
import type { GatePayload } from "@/api/generated/draft/gate";
import { gateLines, type Shown } from "@/actions/lines";
import { verbOf } from "@/console/text";
import { authorsChanged } from "@/document/tint";
import { type ConfirmOptions, useConfirmStore } from "@/stores/confirm";
import { useConsoleStore } from "@/stores/console";

// The write was refused since its files are no longer as they were when it was confirmed, or are held: what the page
// shows of them may be old.
export function changedOnDisk(error: unknown): boolean {
  return error instanceof Refusal && error.refusal?.reason === "conflict";
}

const DECLARE_AUTHOR = "/api/draft/dossier/declare-author";

// The one way the page posts a tier-4 route: it asks the server what the write does, shows it, and posts only on the
// dialog's primary button. Null: the person cancelled, and nothing was sent.
export async function confirmThen(route: string, body: Body, options: ConfirmOptions): Promise<AuthoredResult | null> {
  let result: AuthoredResult | null;
  try {
    result = await useConfirmStore().open(route, body, options);
  } catch (error) {
    useConsoleStore().refused(verbOf(route), error, options.open);
    throw error;
  }
  if (result === null) return null;
  // Here, not in the step that asked: the person may have left it while the write ran.
  if (route === DECLARE_AUTHOR) authorsChanged(String(body.draft));
  useConsoleStore().payload(result.payload, options.open);
  return result;
}

export function authoredShown(result: AuthoredResult, done: string): Shown {
  const notes = (result.payload.notes as string[] | undefined) ?? [];
  const snapshot = result.snapshot ? [`A snapshot was taken first: ${result.snapshot}.`] : [];
  // The wrapper's schema holds the gate's shape; only its verb is a plain string there.
  const gate = result.gate ? gateLines(result.gate as GatePayload) : [];
  return { lines: [...(notes.length ? notes : [done]), ...snapshot, ...gate] };
}
