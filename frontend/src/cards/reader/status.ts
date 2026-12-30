import type { Status } from "@/cards/types";

import type { ReaderContext } from "./context";
import { aged, STALE } from "./labels";

export function statusOf(context: ReaderContext): Status | null {
  const now = context.now;
  if (!now) return null;
  const text = `Reader: ${context.title(now.card)}, ${aged(now)}`;
  return now.why ? { text: `${text}, ${STALE[now.why]}`, state: "stale" } : { text, state: "ok" };
}
