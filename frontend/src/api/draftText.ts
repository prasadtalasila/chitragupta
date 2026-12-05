import { getPayload, postJson } from "@/api/client";
import type { DraftSaved } from "@/api/generated/api/draft-saved";
import validateSaved from "@/api/generated/api/draft-saved.validate.js";
import type { DraftText } from "@/api/generated/api/draft-text";
import validateText from "@/api/generated/api/draft-text.validate.js";
import type { StylePayload } from "@/api/generated/draft/style";
import validateStyle from "@/api/generated/draft/style.validate.js";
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
