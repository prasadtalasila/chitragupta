import { firstErrorPath, getPayload, postJson, Refusal, type Validator } from "@/api/client";
import type { DraftSaved } from "@/api/generated/api/draft-saved";
import validateSaved from "@/api/generated/api/draft-saved.validate.js";
import type { DraftText } from "@/api/generated/api/draft-text";
import validateText from "@/api/generated/api/draft-text.validate.js";
import type { LivePayload } from "@/api/generated/api/draft-style-live";
import validateLive from "@/api/generated/api/draft-style-live.validate.js";
import type { StylePayload } from "@/api/generated/draft/style";
import validateStyle from "@/api/generated/draft/style.validate.js";
import type { StyleDismissPayload } from "@/api/generated/draft/style/dismiss";
import validateDismiss from "@/api/generated/draft/style/dismiss.validate.js";
import type { StyleAddWordPayload } from "@/api/generated/draft/style/add-word";
import validateAddWord from "@/api/generated/draft/style/add-word.validate.js";
import type { StyleRestorePayload } from "@/api/generated/draft/style/restore";
import validateRestore from "@/api/generated/draft/style/restore.validate.js";
import type { StyleSuggestPayload } from "@/api/generated/draft/style/suggest";
import validateSuggest from "@/api/generated/draft/style/suggest.validate.js";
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

// The typing checks of text that need not be on disk. It writes nothing.
export async function getStyleLive(draft: string, text: string): Promise<LivePayload> {
  return (await postJson("/api/draft/style/live", { draft, text }, validateLive))!;
}

const suggesting = new Map<string, Promise<StyleSuggestPayload>>();

// Shared while in flight: the server drops a second identical call.
export function getSuggestions(word: string, draft: string): Promise<StyleSuggestPayload> {
  const path = at("/api/draft/style/suggest", { word, draft });
  const asked = suggesting.get(path) ?? getPayload(path, validateSuggest).finally(() => suggesting.delete(path));
  suggesting.set(path, asked);
  return asked;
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

export function addWord(word: string): Promise<StyleAddWordPayload> {
  return confirmed("/api/draft/style/add-word", { word }, validateAddWord);
}
