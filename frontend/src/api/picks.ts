import { getPayload, postJson } from "@/api/client";
import type { PickTargetsAnswer } from "@/api/generated/api/pick-targets";
import validateTargets from "@/api/generated/api/pick-targets.validate.js";
import type { Picked } from "@/api/generated/api/picked";
import validatePicked from "@/api/generated/api/picked.validate.js";

export interface PickBody {
  draft: string;
  heading: string;
  citekey: string;
  passage: number;
  digest: string;
  expect: string;
}

export function getPickTargets(draft: string | null): Promise<PickTargetsAnswer> {
  return getPayload(`/api/draft/dossier/pick-targets${draft ? `?${new URLSearchParams({ draft })}` : ""}`, validateTargets);
}

export async function postPick(body: PickBody): Promise<Picked> {
  return (await postJson("/api/draft/dossier/pick", body, validatePicked))!;
}

// Of the text the server sent, so the server can tell the passage has not changed since; the body never carries it.
export async function digestOf(text: string): Promise<string> {
  const hashed = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(hashed)].map((byte) => byte.toString(16).padStart(2, "0")).join("");
}
