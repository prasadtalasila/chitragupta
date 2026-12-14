import { getPayload, postJson } from "@/api/client";
import type { AuthoredResult } from "@/api/generated/api/authored";
import type { DraftSaved } from "@/api/generated/api/draft-saved";
import validateSaved from "@/api/generated/api/draft-saved.validate.js";
import type { DraftText } from "@/api/generated/api/draft-text";
import validateText from "@/api/generated/api/draft-text.validate.js";
import type { StylePayload } from "@/api/generated/draft/style";
import validateStyle from "@/api/generated/draft/style.validate.js";
import type { StyleDismissPayload } from "@/api/generated/draft/style/dismiss";
import type { StyleRestorePayload } from "@/api/generated/draft/style/restore";
import { at } from "@/api/steps";

export function getDraftText(draft: string): Promise<DraftText> {
  return getPayload(at("/api/draft/text", { draft }), validateText);
}

export async function saveDraftText(draft: string, text: string, expect: string): Promise<DraftSaved> {
  return (await postJson("/api/draft/text", { draft, text, expect }, validateSaved))!;
}

export function getStyle(draft: string): Promise<StylePayload> {
  return getPayload(at("/api/draft/style", { drafts: draft }), validateStyle);
}

// A card's click is the person's confirmation, so the server's confirmation is asked for and the write posted back
// to back, with no dialog between them.
async function confirmed(route: string, body: Record<string, unknown>): Promise<AuthoredResult> {
  const { askConfirm, postAuthored } = await import("@/api/authored");
  return postAuthored(route, body, (await askConfirm(route, body)).expect);
}

export async function dismissStyle(draft: string, id: string, reason: string): Promise<StyleDismissPayload> {
  const result = await confirmed("/api/draft/style/dismiss", reason ? { draft, id, reason } : { draft, id });
  return result.payload as unknown as StyleDismissPayload;
}

export async function restoreStyle(draft: string, id: string): Promise<StyleRestorePayload> {
  return (await confirmed("/api/draft/style/restore", { draft, id })).payload as unknown as StyleRestorePayload;
}
