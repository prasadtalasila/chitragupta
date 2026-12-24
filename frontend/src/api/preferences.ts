import { getPayload, postJson } from "@/api/client";
import validateAccepted from "@/api/generated/draft/preferences/accept.validate.js";
import validateDeclined from "@/api/generated/draft/preferences/decline.validate.js";
import type { PreferencesPayload as Listed } from "@/api/generated/draft/preferences/list";
import validateList from "@/api/generated/draft/preferences/list.validate.js";
import validateRemoved from "@/api/generated/draft/preferences/remove.validate.js";

export type { PreferenceRow, ProposalRow } from "@/api/generated/draft/preferences/list";
export type PreferencesPayload = Omit<Listed, "verb">;

export function listPreferences(): Promise<PreferencesPayload> {
  return getPayload("/api/draft/preferences/list", validateList);
}

// Each write answers with the whole list. The click is the person's confirmation: these routes have no confirm step.
export async function acceptPreference(id: string): Promise<PreferencesPayload> {
  return (await postJson("/api/draft/preferences/accept", { id }, validateAccepted))!;
}

export async function declinePreference(id: string): Promise<PreferencesPayload> {
  return (await postJson("/api/draft/preferences/decline", { id }, validateDeclined))!;
}

export async function removePreference(id: string): Promise<PreferencesPayload> {
  return (await postJson("/api/draft/preferences/remove", { id }, validateRemoved))!;
}
