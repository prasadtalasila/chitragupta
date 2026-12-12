import { getPayload } from "@/api/client";
import type { ShowPayload } from "@/api/generated/draft/tokens/show";
import validateShow from "@/api/generated/draft/tokens/show.validate.js";
import { at } from "@/api/steps";

export type TokensBy = "draft" | "skill" | "harness" | "session";

export function getTokens(by: TokensBy, draft: string): Promise<ShowPayload> {
  return getPayload(at("/api/draft/tokens/show", draft ? { draft, by } : { by }), validateShow);
}
