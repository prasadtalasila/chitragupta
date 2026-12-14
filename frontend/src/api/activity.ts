import { getPayload } from "@/api/client";
import type { ReviewActivityPayload } from "@/api/generated/review/activity";
import validateActivity from "@/api/generated/review/activity.validate.js";
import { asked } from "@/api/topics";
import type { ActivityAsk } from "@/activity/ask";
import { summaryLine } from "@/activity/marks";
import { logged } from "@/stores/console";

export function getActivity(ask: ActivityAsk): Promise<ReviewActivityPayload> {
  const path = asked("/api/review/activity", {
    since: ask.since,
    draft: ask.draft,
    stale: ask.stale ? "true" : undefined,
    limit: String(ask.limit),
  });
  return logged("review activity", getPayload(path, validateActivity), { open: false, brief: summaryLine }) as Promise<ReviewActivityPayload>;
}
