import type { VerbatimCardsPayload } from "@/api/generated/review/verbatim-cards";
import { shortAge } from "@/cards/sources/labels";
import type { Status } from "@/cards/types";

import type { VerbatimContext } from "./context";

// Whether the last run left the restatement tier out: "none found" would then read as "checked".
export const unchecked = (payload: VerbatimCardsPayload) => payload.restatements.not_run.some((tier) => !tier.partial);

export function statusOf(context: VerbatimContext): Status | null {
  const { payload } = context;
  if (payload?.note) return null;
  if (context.running) return { text: "Verbatim running…", state: "busy" };
  if (!payload) return context.unread ? null : { text: "Verbatim checking…", state: "busy" };
  if (unchecked(payload)) return { text: "Verbatim none", state: "none" };
  const { changed, run_at } = payload.restatements;
  if (changed) return { text: `Verbatim: ${changed} changed`, state: "stale" };
  if (run_at === null) return { text: "Verbatim: age unknown", state: "stale" };
  return { text: `Verbatim ${shortAge(run_at, Date.now())}`, state: "ok" };
}
