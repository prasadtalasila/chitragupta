import { firstErrorPath, getPayload, postJson, Refusal, type Validator } from "@/api/client";
import type { DraftSaved } from "@/api/generated/api/draft-saved";
import validateSaved from "@/api/generated/api/draft-saved.validate.js";
import type { DraftText } from "@/api/generated/api/draft-text";
import validateText from "@/api/generated/api/draft-text.validate.js";
import type { StylePayload } from "@/api/generated/draft/style";
import validateStyle from "@/api/generated/draft/style.validate.js";
import type { StyleDismissPayload } from "@/api/generated/draft/style/dismiss";
import validateDismiss from "@/api/generated/draft/style/dismiss.validate.js";
import type { StyleRestorePayload } from "@/api/generated/draft/style/restore";
import validateRestore from "@/api/generated/draft/style/restore.validate.js";
import { at } from "@/api/steps";

export function getDraftText(draft: string): Promise<DraftText> {
  return getPayload(at("/api/draft/text", { draft }), validateText);
}

// `accepted`: the agent's rewrites in this text, so its words are credited to it. `fixed`: the style fixes the person
// applied in it.
export async function saveDraftText(draft: string, text: string, expect: string, accepted: readonly object[] = [], fixed: readonly object[] = []): Promise<DraftSaved> {
  return (await postJson("/api/draft/text", { draft, text, expect, ...(accepted.length ? { accepted } : {}), ...(fixed.length ? { fixed } : {}) }, validateSaved))!;
}

export function getStyle(draft: string, language = ""): Promise<StylePayload> {
  return getPayload(at("/api/draft/style", { drafts: draft, ...(language && { language }) }), validateStyle);
}

// A card's click is the person's confirmation, so the server's confirmation is asked for and the write posted back
// to back, with no dialog between them.
export async function confirmed<T>(route: string, body: Record<string, unknown>, validate: Validator<T>): Promise<T> {
  const { askConfirm, postAuthored } = await import("@/api/authored");
  const { payload } = await postAuthored(route, body, (await askConfirm(route, body)).expect);
  if (!validate(payload)) throw new Refusal("shape", firstErrorPath(validate));
  return payload;
}

// `language`: the one the finding was listed in, where that is not the draft's own.
export function dismissStyle(draft: string, id: string, reason: string, language = ""): Promise<StyleDismissPayload> {
  return confirmed("/api/draft/style/dismiss", { draft, id, ...(reason && { reason }), ...(language && { language }) }, validateDismiss);
}

export function restoreStyle(draft: string, id: string): Promise<StyleRestorePayload> {
  return confirmed("/api/draft/style/restore", { draft, id }, validateRestore);
}
