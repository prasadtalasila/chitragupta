import { getPayload } from "@/api/client";
import type { DossierDiscoverPayload } from "@/api/generated/draft/dossier/discover";
import validateUse from "@/api/generated/draft/dossier/discover.validate.js";
import { asked } from "@/api/topics";
import { logged } from "@/stores/console";
import type { UsageAsk } from "@/usage/ask";

export function getAnswer(ask: UsageAsk): Promise<DossierDiscoverPayload> {
  const path = asked("/api/draft/dossier/discover", {
    paper: ask.paper,
    draft: ask.draft,
    topic: ask.topic,
    query: ask.q,
    verdict: ask.verdict,
    group_by: ask.group,
    limit: String(ask.limit),
  });
  return logged("draft dossier discover", getPayload(path, validateUse), { open: false }) as Promise<DossierDiscoverPayload>;
}
